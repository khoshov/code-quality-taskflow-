"""Pydantic schemas and domain data models for TaskFlow."""

from dataclasses import dataclass

from pydantic import BaseModel, Field

from taskflow.domain.enums import ProjectHealth, TaskCategory, TaskPriority, TaskStatus

ALLOWED_CATEGORIES = {c.value for c in TaskCategory}
ALLOWED_PRIORITIES = {p.value for p in TaskPriority}
ALLOWED_STATUSES = {s.value for s in TaskStatus}


@dataclass(frozen=True)
class TaskFilter:
    """Encapsulates query parameters for filtering and sorting tasks."""

    status: str | None = None
    priority: str | None = None
    category: str | None = None
    assignee: str | None = None
    search: str | None = None
    sort_by: str | None = None


class TaskCreateRequest(BaseModel):
    """Input payload for creating a task."""

    title: str | None = None
    description: str = ""
    status: str = TaskStatus.TODO.value
    priority: str = TaskPriority.MEDIUM.value
    category: str = TaskCategory.GENERAL.value
    assignee: str = ""
    due_date: str = ""
    estimated_hours: float = 1.0
    actual_hours: float = 0.0


class TaskUpdateRequest(BaseModel):
    """Input payload for updating an existing task."""

    title: str | None = None
    description: str | None = None
    status: str | None = None
    priority: str | None = None
    category: str | None = None
    assignee: str | None = None
    due_date: str | None = None
    estimated_hours: float | None = None
    actual_hours: float | None = None


class AuditLogEntry(BaseModel):
    """Audit trail record for task mutations."""

    id: int
    task_id: int
    action: str
    details: str
    created_at: str


class TaskResponse(BaseModel):
    """Serialized task representation."""

    id: int
    title: str
    description: str
    status: TaskStatus
    priority: TaskPriority
    category: TaskCategory
    assignee: str
    due_date: str
    estimated_hours: float
    actual_hours: float
    urgency_score: int = Field(ge=0, le=100)
    created_at: str
    updated_at: str
    audit_logs: list[AuditLogEntry] | None = None


class AnalyticsSummaryResponse(BaseModel):
    """Aggregated project metrics and risk assessment."""

    total_tasks: int
    by_status: dict[str, int]
    by_priority: dict[str, int]
    by_category: dict[str, int]
    overdue_count: int
    total_estimated_hours: float
    total_actual_hours: float
    completion_rate: float
    high_risk_task_ids: list[int]
    project_health: ProjectHealth
