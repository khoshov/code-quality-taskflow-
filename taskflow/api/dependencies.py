"""FastAPI Dependency Injection providers (DIP)."""

import os

from fastapi import Depends

from taskflow.repositories.database import DEFAULT_DB_PATH, DatabaseManager
from taskflow.repositories.task_repository import TaskRepository
from taskflow.services.analytics_service import AnalyticsService
from taskflow.services.task_service import TaskService


def get_db_manager() -> DatabaseManager:
    db_path = os.environ.get("TASKFLOW_DB") or DEFAULT_DB_PATH
    return DatabaseManager(db_path=db_path)


def get_task_repository(db: DatabaseManager = Depends(get_db_manager)) -> TaskRepository:
    return TaskRepository(db=db)


def get_task_service(repo: TaskRepository = Depends(get_task_repository)) -> TaskService:
    return TaskService(repository=repo)


def get_analytics_service(
    repo: TaskRepository = Depends(get_task_repository),
) -> AnalyticsService:
    return AnalyticsService(repository=repo)
