"""Application entry point for TaskFlow Kanban API."""

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from taskflow.api.routes import WEB_DIR, router


def create_app() -> FastAPI:
    application = FastAPI(
        title="TaskFlow Kanban API",
        description="Refactored Kanban & Risk Management API (Clean Code & SOLID).",
        version="1.0.0",
    )
    application.mount("/static", StaticFiles(directory=WEB_DIR), name="static")
    application.include_router(router)
    return application


app = create_app()
