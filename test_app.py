"""Comprehensive unit, integration, security, and database test suite for TaskFlow Kanban."""

import datetime
import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import app
from taskflow.domain.exceptions import TaskValidationError
from taskflow.domain.scoring import UrgencyCalculator
from taskflow.repositories.database import DatabaseManager


@pytest.fixture(autouse=True)
def temp_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    db_file = str(tmp_path / "test_taskflow.db")
    monkeypatch.setenv("TASKFLOW_DB", db_file)
    yield db_file
    if os.path.exists(db_file):
        os.remove(db_file)


client = TestClient(app)


def test_health() -> None:
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "service": "TaskFlow API"}


def test_kanban_ui_and_static_assets() -> None:
    html_res = client.get("/")
    assert html_res.status_code == 200
    assert "TaskFlow Kanban" in html_res.text
    assert 'closedby="any"' in html_res.text

    css_res = client.get("/static/styles.css")
    assert css_res.status_code == 200
    assert "overscroll-behavior: contain" in css_res.text

    js_res = client.get("/static/app.js")
    assert js_res.status_code == 200
    # Security check (CR-04): zero innerHTML usage in frontend script
    assert "innerHTML" not in js_res.text


def test_create_and_get_task() -> None:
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


@pytest.mark.parametrize(
    ("payload", "expected_detail"),
    [
        ({"title": ""}, "Title is required"),
        ({"title": "ab"}, "Title too short"),
        ({"title": "x" * 125}, "Title too long"),
        ({"title": "Valid title", "status": "unknown"}, "Invalid status"),
        ({"title": "Valid title", "priority": "urgent"}, "Invalid priority"),
        ({"title": "Valid title", "estimated_hours": -5}, "Invalid estimated_hours"),
        ({"title": "Valid title", "estimated_hours": 600}, "Estimated hours cannot exceed 500"),
        ({"title": "Valid title", "due_date": "not-a-date"}, "Invalid due_date format"),
    ],
)
def test_create_task_validation_errors(payload: dict, expected_detail: str) -> None:
    res = client.post("/tasks", json=payload)
    assert res.status_code == 400
    assert expected_detail in res.json()["detail"]


def test_category_fallback_to_general() -> None:
    res = client.post(
        "/tasks",
        json={"title": "Custom category task", "category": "non_existent_cat"},
    )
    assert res.status_code == 201
    assert res.json()["category"] == "general"


def test_update_task_and_transition_rules() -> None:
    create_res = client.post(
        "/tasks",
        json={
            "title": "Implement CI pipeline",
            "priority": "high",
            "category": "devops",
            "estimated_hours": 20,
        },
    )
    task_id = create_res.json()["id"]

    # Moving to review without assignee must fail
    fail_review = client.put(f"/tasks/{task_id}", json={"status": "review"})
    assert fail_review.status_code == 400
    assert "without an assignee" in fail_review.json()["detail"]

    # Assign and move to done
    done_res = client.put(
        f"/tasks/{task_id}",
        json={"status": "done", "assignee": "bob", "actual_hours": 18.5},
    )
    assert done_res.status_code == 200
    assert done_res.json()["urgency_score"] == 0

    # Reopening a done task with non-critical priority must fail
    reopen_fail = client.put(f"/tasks/{task_id}", json={"status": "in_progress"})
    assert reopen_fail.status_code == 400
    assert "unless priority is critical" in reopen_fail.json()["detail"]

    # Reopening with critical priority succeeds
    reopen_ok = client.put(
        f"/tasks/{task_id}",
        json={"status": "in_progress", "priority": "critical"},
    )
    assert reopen_ok.status_code == 200
    assert reopen_ok.json()["status"] == "in_progress"


def test_list_filters_and_sorting() -> None:
    today = datetime.date.today()
    yesterday = (today - datetime.timedelta(days=1)).isoformat()
    tomorrow = (today + datetime.timedelta(days=1)).isoformat()

    client.post(
        "/tasks",
        json={
            "title": "Database migration",
            "description": "Upgrade schema",
            "priority": "low",
            "category": "docs",
            "assignee": "charlie",
            "due_date": tomorrow,
        },
    )
    client.post(
        "/tasks",
        json={
            "title": "Critical prod outage",
            "description": "Fix gateway timeout",
            "status": "blocked",
            "priority": "critical",
            "category": "bug",
            "assignee": "alice",
            "due_date": yesterday,
            "estimated_hours": 45,
        },
    )

    by_assignee = client.get("/tasks", params={"assignee": "alice"}).json()
    assert len(by_assignee) == 1
    assert by_assignee[0]["title"] == "Critical prod outage"

    by_search = client.get("/tasks", params={"search": "migration"}).json()
    assert len(by_search) == 1

    sorted_urgency = client.get("/tasks", params={"sort_by": "urgency"}).json()
    assert sorted_urgency[0]["urgency_score"] >= sorted_urgency[1]["urgency_score"]

    sorted_due = client.get("/tasks", params={"sort_by": "due_date"}).json()
    assert sorted_due[0]["due_date"] == yesterday


def test_analytics_summary_and_health_states() -> None:
    empty_summary = client.get("/tasks/analytics/summary").json()
    assert empty_summary["total_tasks"] == 0
    assert empty_summary["project_health"] == "healthy"

    yesterday = (datetime.date.today() - datetime.timedelta(days=2)).isoformat()
    client.post(
        "/tasks",
        json={
            "title": "Overdue task",
            "priority": "high",
            "category": "security",
            "status": "blocked",
            "due_date": yesterday,
        },
    )
    warn_summary = client.get("/tasks/analytics/summary").json()
    assert warn_summary["overdue_count"] == 1
    assert warn_summary["project_health"] == "warning"

    # Push project into critical health (> 2 blocked tasks)
    for idx in range(3):
        client.post(
            "/tasks",
            json={
                "title": f"Blocked task {idx}",
                "status": "blocked",
                "priority": "critical",
            },
        )
    crit_summary = client.get("/tasks/analytics/summary").json()
    assert crit_summary["project_health"] == "critical"


def test_analytics_ignores_invalid_due_date_in_db(temp_db: str) -> None:
    db = DatabaseManager(temp_db)
    with db.connection() as conn:
        conn.execute(
            """
            INSERT INTO tasks (
                title, description, status, priority, category, assignee,
                due_date, estimated_hours, actual_hours, urgency_score,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "Legacy row",
                "",
                "todo",
                "medium",
                "general",
                "",
                "invalid-iso-date",
                1.0,
                0.0,
                30,
                "now",
                "now",
            ),
        )
    summary = client.get("/tasks/analytics/summary").json()
    assert summary["total_tasks"] == 1
    assert summary["overdue_count"] == 0


def test_delete_and_not_found_errors() -> None:
    assert client.get("/tasks/9999").status_code == 404
    assert client.put("/tasks/9999", json={"title": "Ghost"}).status_code == 404
    assert client.delete("/tasks/9999").status_code == 404

    created = client.post("/tasks", json={"title": "Temporary task"}).json()
    tid = created["id"]
    del_res = client.delete(f"/tasks/{tid}")
    assert del_res.status_code == 200
    assert del_res.json() == {"deleted": True, "task_id": tid}
    assert client.get(f"/tasks/{tid}").status_code == 404


def test_urgency_calculator_edge_cases() -> None:
    ref = datetime.date(2026, 10, 19)
    score_today = UrgencyCalculator.calculate(
        priority="medium",
        category="bug",
        status="todo",
        due_date="2026-10-19",
        estimated_hours=20.0,
        today=ref,
    )
    assert score_today == 76

    score_far = UrgencyCalculator.calculate(
        priority="low",
        category="docs",
        status="todo",
        due_date="2026-12-25",
        estimated_hours=2.0,
        today=ref,
    )
    assert score_far == 8

    score_crit_gen = UrgencyCalculator.calculate(
        priority="critical",
        category="general",
        status="in_progress",
        due_date="2026-10-25",
        estimated_hours=5.0,
        today=ref,
    )
    assert score_crit_gen == 75

    with pytest.raises(TaskValidationError):
        UrgencyCalculator.calculate(
            priority="low",
            category="general",
            status="todo",
            due_date="bad-date",
            estimated_hours=1.0,
            today=ref,
        )


def test_database_rollback_on_error_and_indexes(temp_db: str) -> None:
    db = DatabaseManager(temp_db)
    with db.connection() as conn:
        indexes = {
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='index'").fetchall()
        }
        assert "idx_tasks_status" in indexes
        assert "idx_audit_logs_task_id" in indexes

    with pytest.raises(RuntimeError), db.connection() as conn:
        conn.execute(
            """
            INSERT INTO audit_logs (task_id, action, details, created_at)
            VALUES (1, 'TEST', 'Should rollback', 'now')
            """
        )
        raise RuntimeError("Simulated DB failure")

    with db.connection() as conn:
        rows = conn.execute("SELECT * FROM audit_logs").fetchall()
        assert len(rows) == 0


def test_xss_payload_stored_as_plain_text() -> None:
    xss_title = "<script>alert('xss')</script>"
    res = client.post("/tasks", json={"title": xss_title, "assignee": "<img onerror=alert(1)>"})
    assert res.status_code == 201
    assert res.json()["title"] == xss_title
    assert res.json()["assignee"] == "<img onerror=alert(1)>"
