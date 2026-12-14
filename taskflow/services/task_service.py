"""Task domain service handling validation, workflow transitions, and persistence."""

import datetime
from typing import Any

from taskflow.domain.enums import TaskCategory, TaskPriority, TaskStatus
from taskflow.domain.exceptions import TaskNotFoundError, TaskValidationError
from taskflow.domain.schemas import (
    ALLOWED_CATEGORIES,
    ALLOWED_PRIORITIES,
    ALLOWED_STATUSES,
    TaskCreateRequest,
    TaskFilter,
    TaskUpdateRequest,
)
from taskflow.domain.scoring import UrgencyCalculator
from taskflow.repositories.task_repository import TaskRepository

MIN_TITLE_LENGTH = 3
MAX_TITLE_LENGTH = 120
MAX_ESTIMATED_HOURS = 500.0


class TaskService:
    """Orchestrates task lifecycle, domain validation, and urgency calculation."""

    def __init__(self, repository: TaskRepository) -> None:
        self.repository = repository

    def create_task(self, payload: TaskCreateRequest) -> dict[str, Any]:
        clean_title = self._validate_title(payload.title)
        self._validate_status_and_priority(payload.status, payload.priority)
        self._validate_estimated_hours(payload.estimated_hours)
        normalized_category = self._normalize_category(payload.category)

        score = UrgencyCalculator.calculate(
            priority=payload.priority,
            category=normalized_category,
            status=payload.status,
            due_date=payload.due_date,
            estimated_hours=payload.estimated_hours,
        )

        now = self._utc_now()
        task_data = {
            "title": clean_title,
            "description": payload.description,
            "status": payload.status,
            "priority": payload.priority,
            "category": normalized_category,
            "assignee": payload.assignee,
            "due_date": payload.due_date,
            "estimated_hours": float(payload.estimated_hours),
            "actual_hours": float(payload.actual_hours),
            "urgency_score": score,
            "created_at": now,
            "updated_at": now,
        }
        details = f"Created task '{clean_title}' with urgency {score}"
        return self.repository.create(task_data, details)

    def get_task(self, task_id: int) -> dict[str, Any]:
        task = self.repository.get_by_id(task_id, include_audit=True)
        if not task:
            raise TaskNotFoundError("Task not found")
        return task

    def update_task(self, task_id: int, payload: TaskUpdateRequest) -> dict[str, Any]:
        existing = self.repository.get_by_id(task_id, include_audit=False)
        if not existing:
            raise TaskNotFoundError("Task not found")

        merged = self._merge_update_payload(existing, payload)
        clean_title = self._validate_title(merged["title"])
        self._validate_status_and_priority(merged["status"], merged["priority"])
        self._validate_estimated_hours(float(merged["estimated_hours"]))
        self._validate_transition_rules(
            old_status=existing["status"],
            new_status=merged["status"],
            priority=merged["priority"],
            assignee=merged["assignee"],
        )

        score = UrgencyCalculator.calculate(
            priority=merged["priority"],
            category=merged["category"],
            status=merged["status"],
            due_date=merged["due_date"],
            estimated_hours=float(merged["estimated_hours"]),
        )

        merged["title"] = clean_title
        merged["urgency_score"] = score
        merged["updated_at"] = self._utc_now()

        details = f"Status {existing['status']}->{merged['status']}, urgency={score}"
        return self.repository.update(task_id, merged, details)

    def delete_task(self, task_id: int) -> dict[str, Any]:
        deleted = self.repository.delete(task_id)
        if not deleted:
            raise TaskNotFoundError("Task not found")
        return {"deleted": True, "task_id": task_id}

    def list_tasks(self, filters: TaskFilter) -> list[dict[str, Any]]:
        return self.repository.list_tasks(filters)

    @staticmethod
    def _validate_title(title: str | None) -> str:
        if not title:
            raise TaskValidationError("Title is required")
        stripped = title.strip()
        if len(stripped) < MIN_TITLE_LENGTH:
            raise TaskValidationError("Title too short")
        if len(title) > MAX_TITLE_LENGTH:
            raise TaskValidationError("Title too long")
        return stripped

    @staticmethod
    def _validate_status_and_priority(status: str, priority: str) -> None:
        if status not in ALLOWED_STATUSES:
            raise TaskValidationError("Invalid status")
        if priority not in ALLOWED_PRIORITIES:
            raise TaskValidationError("Invalid priority")

    @staticmethod
    def _validate_estimated_hours(hours: float | None) -> None:
        if hours is None or hours < 0:
            raise TaskValidationError("Invalid estimated_hours")
        if hours > MAX_ESTIMATED_HOURS:
            raise TaskValidationError("Estimated hours cannot exceed 500")

    @staticmethod
    def _normalize_category(category: str) -> str:
        return category if category in ALLOWED_CATEGORIES else TaskCategory.GENERAL.value

    @staticmethod
    def _validate_transition_rules(
        old_status: str, new_status: str, priority: str, assignee: str
    ) -> None:
        if (
            old_status == TaskStatus.DONE.value
            and new_status != TaskStatus.DONE.value
            and priority != TaskPriority.CRITICAL.value
        ):
            raise TaskValidationError("Cannot reopen completed task unless priority is critical")
        if new_status == TaskStatus.REVIEW.value and not assignee:
            raise TaskValidationError("Cannot move task to review without an assignee")

    @staticmethod
    def _merge_update_payload(
        existing: dict[str, Any], payload: TaskUpdateRequest
    ) -> dict[str, Any]:
        updates = payload.model_dump(exclude_unset=True)
        merged = dict(existing)
        for key, value in updates.items():
            if value is not None:
                merged[key] = value
        merged["estimated_hours"] = float(merged["estimated_hours"])
        merged["actual_hours"] = float(merged["actual_hours"])
        return merged

    @staticmethod
    def _utc_now() -> str:
        return datetime.datetime.now(datetime.UTC).isoformat()
