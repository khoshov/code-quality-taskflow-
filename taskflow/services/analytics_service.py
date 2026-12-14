"""Analytics service computing project KPIs and health assessment."""

import datetime
from typing import Any

from taskflow.domain.enums import ProjectHealth, TaskPriority, TaskStatus
from taskflow.domain.schemas import TaskFilter
from taskflow.repositories.task_repository import TaskRepository

HIGH_RISK_SCORE_THRESHOLD = 75
CRITICAL_OVERDUE_LIMIT = 3
CRITICAL_HIGH_RISK_LIMIT = 5
CRITICAL_BLOCKED_LIMIT = 2
WARNING_HIGH_RISK_LIMIT = 2


class AnalyticsService:
    """Computes aggregated task statistics and overall project health (SRP)."""

    def __init__(self, repository: TaskRepository) -> None:
        self.repository = repository

    def generate_summary(self, today: datetime.date | None = None) -> dict[str, Any]:
        tasks = self.repository.list_tasks(TaskFilter())
        ref_date = today or datetime.date.today()

        by_status = {s.value: 0 for s in TaskStatus}
        by_priority = {p.value: 0 for p in TaskPriority}
        by_category: dict[str, int] = {}
        high_risk_ids: list[int] = []
        overdue_count = 0
        total_est = 0.0
        total_act = 0.0

        for task in tasks:
            status = task.get("status", TaskStatus.TODO.value)
            priority = task.get("priority", TaskPriority.MEDIUM.value)
            category = task.get("category", "general")

            by_status[status] = by_status.get(status, 0) + 1
            by_priority[priority] = by_priority.get(priority, 0) + 1
            by_category[category] = by_category.get(category, 0) + 1

            total_est += float(task.get("estimated_hours") or 0.0)
            total_act += float(task.get("actual_hours") or 0.0)

            overdue_count += int(self._is_overdue(task, ref_date))
            if self._is_high_risk(task):
                high_risk_ids.append(int(task["id"]))

        total = len(tasks)
        done_count = by_status[TaskStatus.DONE.value]
        completion_rate = round((done_count / total) * 100.0, 2) if total else 0.0
        health = self._evaluate_health(
            overdue_count=overdue_count,
            high_risk_count=len(high_risk_ids),
            blocked_count=by_status.get(TaskStatus.BLOCKED.value, 0),
        )

        return {
            "total_tasks": total,
            "by_status": by_status,
            "by_priority": by_priority,
            "by_category": by_category,
            "overdue_count": overdue_count,
            "total_estimated_hours": round(total_est, 2),
            "total_actual_hours": round(total_act, 2),
            "completion_rate": completion_rate,
            "high_risk_task_ids": sorted(high_risk_ids),
            "project_health": health.value,
        }

    @staticmethod
    def _is_overdue(task: dict[str, Any], today: datetime.date) -> bool:
        if task.get("status") == TaskStatus.DONE.value or not task.get("due_date"):
            return False
        try:
            due_dt = datetime.date.fromisoformat(str(task["due_date"]))
            return due_dt < today
        except ValueError:
            return False

    @staticmethod
    def _is_high_risk(task: dict[str, Any]) -> bool:
        return (
            task.get("status") != TaskStatus.DONE.value
            and int(task.get("urgency_score", 0)) >= HIGH_RISK_SCORE_THRESHOLD
        )

    @staticmethod
    def _evaluate_health(
        overdue_count: int, high_risk_count: int, blocked_count: int
    ) -> ProjectHealth:
        if (
            overdue_count > CRITICAL_OVERDUE_LIMIT
            or high_risk_count > CRITICAL_HIGH_RISK_LIMIT
            or blocked_count > CRITICAL_BLOCKED_LIMIT
        ):
            return ProjectHealth.CRITICAL
        if overdue_count > 0 or high_risk_count > WARNING_HIGH_RISK_LIMIT or blocked_count > 0:
            return ProjectHealth.WARNING
        return ProjectHealth.HEALTHY
