"""Data models for tracking remediation tasks."""

from __future__ import annotations

import time
from enum import Enum

from pydantic import BaseModel, Field


class TaskStatus(str, Enum):
    PENDING = "pending"
    SESSION_CREATED = "session_created"
    IN_PROGRESS = "in_progress"
    WAITING_FOR_USER = "waiting_for_user"
    COMPLETED = "completed"
    FAILED = "failed"


class RemediationTask(BaseModel):
    """Tracks a single issue → Devin session → PR remediation."""

    task_id: str
    issue_number: int
    issue_title: str
    issue_url: str
    issue_body: str = ""
    repo: str
    status: TaskStatus = TaskStatus.PENDING
    devin_session_id: str | None = None
    devin_session_url: str | None = None
    pull_request_url: str | None = None
    error_message: str | None = None
    created_at: float = Field(default_factory=time.time)
    updated_at: float = Field(default_factory=time.time)
    completed_at: float | None = None

    def mark_status(self, status: TaskStatus) -> None:
        self.status = status
        self.updated_at = time.time()
        if status in (TaskStatus.COMPLETED, TaskStatus.FAILED):
            self.completed_at = time.time()


class TaskStore:
    """Simple in-memory store for remediation tasks."""

    def __init__(self) -> None:
        self._tasks: dict[str, RemediationTask] = {}

    def add(self, task: RemediationTask) -> None:
        self._tasks[task.task_id] = task

    def get(self, task_id: str) -> RemediationTask | None:
        return self._tasks.get(task_id)

    def get_by_issue(self, issue_number: int) -> RemediationTask | None:
        for task in self._tasks.values():
            if task.issue_number == issue_number:
                return task
        return None

    def all(self) -> list[RemediationTask]:
        return sorted(self._tasks.values(), key=lambda t: t.created_at, reverse=True)

    def summary(self) -> dict:
        tasks = self.all()
        total = len(tasks)
        by_status = {}
        for task in tasks:
            by_status[task.status.value] = by_status.get(task.status.value, 0) + 1

        completed = by_status.get(TaskStatus.COMPLETED.value, 0)
        failed = by_status.get(TaskStatus.FAILED.value, 0)
        success_rate = (completed / (completed + failed) * 100) if (completed + failed) > 0 else 0.0

        return {
            "total_tasks": total,
            "by_status": by_status,
            "success_rate": round(success_rate, 1),
            "completed": completed,
            "failed": failed,
            "in_progress": total - completed - failed,
        }


# Global store
task_store = TaskStore()
