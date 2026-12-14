"""Domain enumerations for task statuses, priorities, categories, and health."""

from enum import StrEnum


class TaskStatus(StrEnum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    REVIEW = "review"
    DONE = "done"
    BLOCKED = "blocked"


class TaskPriority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class TaskCategory(StrEnum):
    BUG = "bug"
    FEATURE = "feature"
    DEVOPS = "devops"
    SECURITY = "security"
    DOCS = "docs"
    GENERAL = "general"


class ProjectHealth(StrEnum):
    HEALTHY = "healthy"
    WARNING = "warning"
    CRITICAL = "critical"


class SortOrder(StrEnum):
    ID = "id"
    URGENCY = "urgency"
    DUE_DATE = "due_date"
