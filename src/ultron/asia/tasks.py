"""Small, auditable task lifecycle primitives for ASIA."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from time import time
from typing import Any
from uuid import uuid4


class TaskStatus(str, Enum):
    PLANNED = "planned"
    RUNNING = "running"
    WAITING_APPROVAL = "waiting_approval"
    SUCCEEDED = "succeeded"
    PARTIAL = "partial"
    FAILED = "failed"
    CANCELLED = "cancelled"


_TERMINAL = {TaskStatus.SUCCEEDED, TaskStatus.PARTIAL, TaskStatus.FAILED, TaskStatus.CANCELLED}


@dataclass(frozen=True, slots=True)
class TaskEvent:
    kind: str
    message: str
    timestamp: float


@dataclass(slots=True)
class ASIATask:
    """In-memory task record; persistence is intentionally delegated to a store."""

    goal: str
    task_id: str = field(default_factory=lambda: uuid4().hex)
    status: TaskStatus = TaskStatus.PLANNED
    completed_steps: list[str] = field(default_factory=list)
    pending_steps: list[str] = field(default_factory=list)
    events: list[TaskEvent] = field(default_factory=list)
    result_summary: str = ""
    failure_reason: str = ""

    def __post_init__(self) -> None:
        if not self.goal.strip():
            raise ValueError("task goal must not be empty")
        self._record("created", "Task created")

    def _record(self, kind: str, message: str) -> None:
        self.events.append(TaskEvent(kind, message, time()))

    def start(self) -> None:
        if self.status is not TaskStatus.PLANNED:
            raise ValueError(f"cannot start task in state {self.status.value}")
        self.status = TaskStatus.RUNNING
        self._record("started", "Task execution started")

    def require_approval(self, description: str) -> None:
        if self.status is not TaskStatus.RUNNING:
            raise ValueError("approval can only be requested while task is running")
        if not description.strip():
            raise ValueError("approval description must not be empty")
        self.status = TaskStatus.WAITING_APPROVAL
        self._record("approval_required", description)

    def resume_after_approval(self, *, approved: bool) -> None:
        if self.status is not TaskStatus.WAITING_APPROVAL:
            raise ValueError("task is not waiting for approval")
        if approved:
            self.status = TaskStatus.RUNNING
            self._record("approval_granted", "User approved the pending action")
        else:
            self.status = TaskStatus.CANCELLED
            self._record("approval_denied", "User declined the pending action")

    def complete_step(self, description: str) -> None:
        if self.status is not TaskStatus.RUNNING:
            raise ValueError("steps can only complete while task is running")
        if not description.strip():
            raise ValueError("step description must not be empty")
        self.completed_steps.append(description)
        self._record("step_completed", description)

    def finish(self, summary: str, *, partial: bool = False) -> None:
        if self.status is not TaskStatus.RUNNING:
            raise ValueError("only a running task can finish")
        if not summary.strip():
            raise ValueError("result summary must not be empty")
        self.result_summary = summary
        self.status = TaskStatus.PARTIAL if partial else TaskStatus.SUCCEEDED
        self._record("finished", summary)

    def fail(self, reason: str) -> None:
        if self.status not in {TaskStatus.RUNNING, TaskStatus.WAITING_APPROVAL}:
            raise ValueError(f"cannot fail task in state {self.status.value}")
        if not reason.strip():
            raise ValueError("failure reason must not be empty")
        self.failure_reason = reason
        self.status = TaskStatus.FAILED
        self._record("failed", reason)

    def cancel(self, reason: str = "Cancelled by user") -> None:
        if self.status in _TERMINAL:
            raise ValueError("terminal task cannot be cancelled")
        self.status = TaskStatus.CANCELLED
        self._record("cancelled", reason)

    def report(self) -> dict[str, Any]:
        """Return an evidence-based status summary; no success inferred from intent."""
        return {
            "task_id": self.task_id,
            "goal": self.goal,
            "status": self.status.value,
            "completed_steps": list(self.completed_steps),
            "pending_steps": list(self.pending_steps),
            "result_summary": self.result_summary,
            "failure_reason": self.failure_reason,
            "event_count": len(self.events),
        }
