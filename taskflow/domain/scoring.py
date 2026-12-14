"""Pure domain service for calculating task urgency scores using declarative tables."""

import datetime

from taskflow.domain.enums import TaskCategory, TaskPriority, TaskStatus
from taskflow.domain.exceptions import TaskValidationError

BASE_SCORE = 10
MIN_SCORE = 0
MAX_SCORE = 100

PRIORITY_BASE_WEIGHTS: dict[str, int] = {
    TaskPriority.CRITICAL.value: 50,
    TaskPriority.HIGH.value: 35,
    TaskPriority.MEDIUM.value: 20,
    TaskPriority.LOW.value: 5,
}

PRIORITY_CATEGORY_BONUSES: dict[tuple[str, str], int] = {
    (TaskPriority.CRITICAL.value, TaskCategory.SECURITY.value): 30,
    (TaskPriority.CRITICAL.value, TaskCategory.BUG.value): 20,
    (TaskPriority.CRITICAL.value, TaskCategory.DEVOPS.value): 15,
    (TaskPriority.HIGH.value, TaskCategory.SECURITY.value): 25,
    (TaskPriority.HIGH.value, TaskCategory.BUG.value): 15,
    (TaskPriority.HIGH.value, TaskCategory.FEATURE.value): 10,
    (TaskPriority.MEDIUM.value, TaskCategory.SECURITY.value): 15,
    (TaskPriority.MEDIUM.value, TaskCategory.BUG.value): 10,
    (TaskPriority.LOW.value, TaskCategory.DOCS.value): -2,
}

CRITICAL_DEFAULT_BONUS = 5
DUE_DATE_THRESHOLDS: list[tuple[int, int]] = [
    (-1, 40),  # overdue (< 0 days left)
    (0, 30),  # due today
    (2, 20),  # due within 2 days
    (7, 10),  # due within 7 days
]
FAR_FUTURE_DAYS = 30
FAR_FUTURE_PENALTY = -5

HIGH_ESTIMATE_HOURS = 40.0
MEDIUM_ESTIMATE_HOURS = 16.0
HIGH_ESTIMATE_BONUS = 12
MEDIUM_ESTIMATE_BONUS = 6
BLOCKED_BONUS = 15


class UrgencyCalculator:
    """Calculates a normalized [0..100] urgency score without deep branching."""

    @classmethod
    def calculate(
        cls,
        priority: str,
        category: str,
        status: str,
        due_date: str,
        estimated_hours: float,
        today: datetime.date | None = None,
    ) -> int:
        if status == TaskStatus.DONE.value:
            return MIN_SCORE

        score = (
            BASE_SCORE
            + cls._priority_and_category_delta(priority, category)
            + cls._due_date_delta(due_date, today)
            + cls._estimate_delta(estimated_hours)
            + (BLOCKED_BONUS if status == TaskStatus.BLOCKED.value else 0)
        )
        return max(MIN_SCORE, min(MAX_SCORE, score))

    @staticmethod
    def _priority_and_category_delta(priority: str, category: str) -> int:
        base = PRIORITY_BASE_WEIGHTS.get(priority, 5)
        key = (priority, category)
        if key in PRIORITY_CATEGORY_BONUSES:
            return base + PRIORITY_CATEGORY_BONUSES[key]
        if priority == TaskPriority.CRITICAL.value:
            return base + CRITICAL_DEFAULT_BONUS
        return base

    @staticmethod
    def _due_date_delta(due_date: str, today: datetime.date | None = None) -> int:
        if not due_date:
            return 0
        try:
            due_dt = datetime.date.fromisoformat(due_date)
        except ValueError as exc:
            raise TaskValidationError("Invalid due_date format, expected YYYY-MM-DD") from exc

        ref_date = today or datetime.date.today()
        days_left = (due_dt - ref_date).days

        for max_days, bonus in DUE_DATE_THRESHOLDS:
            if days_left <= max_days:
                return bonus
        return FAR_FUTURE_PENALTY if days_left > FAR_FUTURE_DAYS else 0

    @staticmethod
    def _estimate_delta(estimated_hours: float) -> int:
        if estimated_hours > HIGH_ESTIMATE_HOURS:
            return HIGH_ESTIMATE_BONUS
        if estimated_hours > MEDIUM_ESTIMATE_HOURS:
            return MEDIUM_ESTIMATE_BONUS
        return 0
