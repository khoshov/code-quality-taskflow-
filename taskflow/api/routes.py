"""HTTP REST API and Web UI endpoints for TaskFlow Kanban."""

from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse

from taskflow.api.dependencies import get_analytics_service, get_task_service
from taskflow.domain.exceptions import TaskNotFoundError, TaskValidationError
from taskflow.domain.schemas import (
    AnalyticsSummaryResponse,
    TaskCreateRequest,
    TaskFilter,
    TaskResponse,
    TaskUpdateRequest,
)
from taskflow.services.analytics_service import AnalyticsService
from taskflow.services.task_service import TaskService

WEB_DIR = Path(__file__).resolve().parent.parent / "web"

router = APIRouter()


def get_task_filter(
    status: str | None = Query(default=None, description="Filter by task status"),
    priority: str | None = Query(default=None, description="Filter by task priority"),
    category: str | None = Query(default=None, description="Filter by category"),
    assignee: str | None = Query(default=None, description="Filter by assignee username"),
    search: str | None = Query(default=None, description="Search substring in title/description"),
    sort_by: str | None = Query(default=None, description="Sort by: id, urgency, due_date"),
) -> TaskFilter:
    return TaskFilter(
        status=status,
        priority=priority,
        category=category,
        assignee=assignee,
        search=search,
        sort_by=sort_by,
    )


@router.get("/", include_in_schema=False)
def kanban_board() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


@router.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "TaskFlow API"}


@router.post("/tasks", response_model=TaskResponse, status_code=201)
def create_task(
    payload: TaskCreateRequest,
    service: TaskService = Depends(get_task_service),
) -> dict[str, Any]:
    try:
        return service.create_task(payload)
    except TaskValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/tasks", response_model=list[TaskResponse])
def list_tasks(
    filters: TaskFilter = Depends(get_task_filter),
    service: TaskService = Depends(get_task_service),
) -> list[dict[str, Any]]:
    return service.list_tasks(filters)


@router.get("/tasks/analytics/summary", response_model=AnalyticsSummaryResponse)
def get_analytics(
    analytics: AnalyticsService = Depends(get_analytics_service),
) -> dict[str, Any]:
    return analytics.generate_summary()


@router.get("/tasks/{task_id}", response_model=TaskResponse)
def get_task(
    task_id: int,
    service: TaskService = Depends(get_task_service),
) -> dict[str, Any]:
    try:
        return service.get_task(task_id)
    except TaskNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.put("/tasks/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: int,
    payload: TaskUpdateRequest,
    service: TaskService = Depends(get_task_service),
) -> dict[str, Any]:
    try:
        return service.update_task(task_id, payload)
    except TaskNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except TaskValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/tasks/{task_id}")
def delete_task(
    task_id: int,
    service: TaskService = Depends(get_task_service),
) -> dict[str, Any]:
    try:
        return service.delete_task(task_id)
    except TaskNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
