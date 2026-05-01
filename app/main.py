"""FastAPI application — webhook receiver and observability dashboard."""

from __future__ import annotations

import logging
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.config import settings
from app.models import TaskStatus, task_store
from app.webhook import handle_issue_event, verify_signature

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Superset Vulnerability Remediation System",
    description=(
        "Event-driven system that receives GitHub issue webhooks "
        "and triggers Devin AI sessions to auto-remediate vulnerabilities."
    ),
    version="1.0.0",
)

templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


# ---------- Health ----------


@app.get("/health")
async def health() -> dict:
    return {
        "status": "healthy",
        "uptime_seconds": round(time.time() - _start_time, 1),
        "version": "1.0.0",
    }


_start_time = time.time()


# ---------- Webhook ----------


@app.post("/webhook/github")
async def github_webhook(request: Request) -> dict:
    """Receive GitHub webhook events and trigger remediation."""
    body = await request.body()

    # Verify webhook signature
    signature = request.headers.get("X-Hub-Signature-256", "")
    if settings.github_webhook_secret and not verify_signature(body, signature):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    event_type = request.headers.get("X-GitHub-Event", "")
    if event_type != "issues":
        return {"status": "ignored", "reason": f"Event type '{event_type}' not handled"}

    payload = await request.json()
    return await handle_issue_event(payload)


# ---------- API ----------


@app.get("/api/tasks")
async def list_tasks() -> dict:
    """List all remediation tasks with their current status."""
    tasks = task_store.all()
    return {
        "tasks": [task.model_dump() for task in tasks],
        "summary": task_store.summary(),
    }


@app.get("/api/tasks/{task_id}")
async def get_task(task_id: str) -> dict:
    """Get details of a specific remediation task."""
    task = task_store.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task.model_dump()


@app.get("/api/metrics")
async def metrics() -> dict:
    """Return observability metrics for the remediation system."""
    summary = task_store.summary()
    tasks = task_store.all()

    # Compute average remediation time for completed tasks
    completed_tasks = [t for t in tasks if t.status == TaskStatus.COMPLETED and t.completed_at]
    avg_time = 0.0
    if completed_tasks:
        times = [t.completed_at - t.created_at for t in completed_tasks if t.completed_at]
        avg_time = sum(times) / len(times) if times else 0.0

    return {
        "total_issues_processed": summary["total_tasks"],
        "success_rate_percent": summary["success_rate"],
        "completed": summary["completed"],
        "failed": summary["failed"],
        "in_progress": summary["in_progress"],
        "average_remediation_time_seconds": round(avg_time, 1),
        "by_status": summary["by_status"],
        "uptime_seconds": round(time.time() - _start_time, 1),
    }


# ---------- Dashboard ----------


@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request) -> HTMLResponse:
    """Render the observability dashboard."""
    tasks = task_store.all()
    summary = task_store.summary()
    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "tasks": tasks,
            "summary": summary,
            "uptime": round(time.time() - _start_time, 1),
        },
    )


# ---------- Simulation endpoint (for demo) ----------


@app.post("/simulate/issue")
async def simulate_issue(request: Request) -> dict:
    """Simulate a GitHub issue webhook for demo/testing purposes.

    Send a JSON body with: {"title": "...", "body": "...", "number": 1}
    """
    data = await request.json()
    payload = {
        "action": "opened",
        "issue": {
            "number": data.get("number", 1),
            "title": data.get("title", "Test vulnerability"),
            "body": data.get("body", "Test issue body"),
            "html_url": f"https://github.com/{settings.github_repo}/issues/{data.get('number', 1)}",
            "labels": [{"name": "vulnerability"}],
        },
        "repository": {
            "full_name": settings.github_repo,
        },
    }
    return await handle_issue_event(payload)
