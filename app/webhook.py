"""GitHub webhook processing and Devin session orchestration."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import logging
import uuid

from app.config import settings
from app.devin_client import create_session, get_session
from app.models import RemediationTask, TaskStatus, task_store

logger = logging.getLogger(__name__)

REMEDIATION_LABEL = "vulnerability"


def verify_signature(payload: bytes, signature: str) -> bool:
    """Verify GitHub webhook HMAC-SHA256 signature."""
    if not settings.github_webhook_secret:
        return True  # skip verification in dev mode
    expected = hmac.new(
        settings.github_webhook_secret.encode(),
        payload,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(f"sha256={expected}", signature)


def _build_prompt(issue: dict, repo: str) -> str:
    """Build a Devin session prompt from a GitHub issue."""
    return f"""You are remediating a security/configuration vulnerability in Apache Superset.

**Repository**: {repo}
**Issue #{issue['number']}**: {issue['title']}

## Issue Description
{issue['body']}

## Instructions
1. Clone the repository and check out the `master` branch.
2. Create a new branch for your fix.
3. Implement the fix as described in the issue.
4. Ensure all changes pass linting (`pre-commit run --files <changed-files>`).
5. Create a PR that references this issue (include "Fixes #{issue['number']}" in the PR body).
6. The PR should have a clear title following conventional commits (e.g., `fix(config): ...`).

Important: Only make the minimal changes needed to fix the described vulnerability. Do not refactor unrelated code.
"""


async def handle_issue_event(payload: dict) -> dict:
    """Process a GitHub issues webhook event.

    Triggers a Devin session when an issue is opened or labeled with
    the 'vulnerability' label.
    """
    action = payload.get("action")
    issue = payload.get("issue", {})
    repo_data = payload.get("repository", {})
    repo = repo_data.get("full_name", settings.github_repo)

    labels = [label.get("name", "") for label in issue.get("labels", [])]

    # Only trigger on issue opened or labeled with vulnerability label
    should_trigger = (
        action in ("opened", "labeled")
        and REMEDIATION_LABEL in labels
    )

    if not should_trigger:
        return {
            "status": "skipped",
            "reason": f"Action '{action}' with labels {labels} does not match trigger criteria",
        }

    # Check if we already have a task for this issue
    existing = task_store.get_by_issue(issue["number"])
    if existing and existing.status not in (TaskStatus.FAILED,):
        return {
            "status": "skipped",
            "reason": f"Task already exists for issue #{issue['number']} (status: {existing.status.value})",
        }

    # Create remediation task
    task_id = f"task-{uuid.uuid4().hex[:12]}"
    task = RemediationTask(
        task_id=task_id,
        issue_number=issue["number"],
        issue_title=issue["title"],
        issue_url=issue["html_url"],
        repo=repo,
    )
    task_store.add(task)
    logger.info("Created remediation task %s for issue #%d", task_id, issue["number"])

    # Fire-and-forget: create Devin session and poll in background
    asyncio.create_task(_create_and_monitor(task))

    return {
        "status": "triggered",
        "task_id": task_id,
        "issue_number": issue["number"],
    }


async def _create_and_monitor(task: RemediationTask) -> None:
    """Create a Devin session and poll until completion."""
    try:
        prompt = _build_prompt(
            {
                "number": task.issue_number,
                "title": task.issue_title,
                "body": _get_issue_body(task),
            },
            task.repo,
        )

        session = await create_session(
            prompt=prompt,
            repos=[task.repo],
            tags=["vuln-remediation", f"issue-{task.issue_number}"],
        )

        session_id = session.get("session_id", "")
        devin_id = f"devin-{session_id}" if not session_id.startswith("devin-") else session_id

        task.devin_session_id = devin_id
        task.devin_session_url = f"https://app.devin.ai/sessions/{session_id}"
        task.mark_status(TaskStatus.SESSION_CREATED)

        logger.info("Devin session %s created for task %s", devin_id, task.task_id)

        # Poll for completion
        await _poll_session(task)

    except Exception:
        logger.exception("Failed to create/monitor session for task %s", task.task_id)
        task.error_message = "Session creation or monitoring failed"
        task.mark_status(TaskStatus.FAILED)


async def _poll_session(task: RemediationTask) -> None:
    """Poll a Devin session until it completes or fails."""
    if not task.devin_session_id:
        return

    max_polls = settings.max_poll_duration_seconds // settings.poll_interval_seconds

    for _ in range(max_polls):
        await asyncio.sleep(settings.poll_interval_seconds)

        try:
            session = await get_session(task.devin_session_id)
        except Exception:
            logger.exception("Failed to poll session %s", task.devin_session_id)
            continue

        status = session.get("status", "")
        status_detail = session.get("status_detail", "")
        pull_requests = session.get("pull_requests", [])

        logger.info(
            "Session %s: status=%s detail=%s PRs=%d",
            task.devin_session_id,
            status,
            status_detail,
            len(pull_requests),
        )

        # Update task status based on session state
        if status == "running":
            if status_detail == "working":
                task.mark_status(TaskStatus.IN_PROGRESS)
            elif status_detail == "waiting_for_user":
                task.mark_status(TaskStatus.WAITING_FOR_USER)
            elif status_detail == "finished":
                if pull_requests:
                    task.pull_request_url = pull_requests[0].get("url", "")
                task.mark_status(TaskStatus.COMPLETED)
                logger.info("Task %s completed with PR: %s", task.task_id, task.pull_request_url)
                return

        elif status in ("exit", "suspended"):
            if status_detail == "finished" or pull_requests:
                if pull_requests:
                    task.pull_request_url = pull_requests[0].get("url", "")
                task.mark_status(TaskStatus.COMPLETED)
                return
            task.error_message = f"Session ended: {status}/{status_detail}"
            task.mark_status(TaskStatus.FAILED)
            return

        elif status == "error":
            task.error_message = f"Session error: {status_detail}"
            task.mark_status(TaskStatus.FAILED)
            return

    # Timeout
    task.error_message = "Polling timed out"
    task.mark_status(TaskStatus.FAILED)


def _get_issue_body(task: RemediationTask) -> str:
    """Fetch the issue body from the task (stored at creation time via webhook)."""
    # The body is passed through the webhook payload
    # For simulation, we use the issue title as context
    return task.issue_title
