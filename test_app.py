import os
import pytest
from fastapi.testclient import TestClient
from app import app


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    db_file = tmp_path / "test_mvp.db"
    monkeypatch.setenv("TASKFLOW_DB", str(db_file))
    yield str(db_file)
    if os.path.exists(db_file):
        os.remove(db_file)


client = TestClient(app)


def test_health():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_kanban_board_html():
    res = client.get("/")
    assert res.status_code == 200
    assert "TaskFlow Kanban MVP" in res.text


def test_create_and_get_task():
    res = client.post(
        "/tasks",
        json={
            "title": "Fix authentication bug",
            "description": "JWT token expires improperly",
            "priority": "critical",
            "category": "security",
            "assignee": "alice",
            "estimated_hours": 8,
        },
    )
    assert res.status_code == 201
    data = res.json()
    assert data["title"] == "Fix authentication bug"
    assert data["urgency_score"] == 90

    task_id = data["id"]
    get_res = client.get(f"/tasks/{task_id}")
    assert get_res.status_code == 200
    assert len(get_res.json()["audit_logs"]) == 1
