"""Data access repository for tasks and audit logs."""

from typing import Any

from taskflow.domain.enums import SortOrder
from taskflow.domain.schemas import TaskFilter
from taskflow.repositories.database import DatabaseManager

SORT_CLAUSES: dict[str, str] = {
    SortOrder.URGENCY.value: "ORDER BY urgency_score DESC",
    SortOrder.DUE_DATE.value: "ORDER BY due_date ASC",
}
DEFAULT_SORT_CLAUSE = "ORDER BY id DESC"


class TaskRepository:
    """Encapsulates all SQL queries for tasks and audit logs (SRP / DIP)."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def create(self, task_data: dict[str, Any], audit_details: str) -> dict[str, Any]:
        with self.db.connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO tasks (
                    title, description, status, priority, category, assignee,
                    due_date, estimated_hours, actual_hours, urgency_score,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task_data["title"],
                    task_data["description"],
                    task_data["status"],
                    task_data["priority"],
                    task_data["category"],
                    task_data["assignee"],
                    task_data["due_date"],
                    task_data["estimated_hours"],
                    task_data["actual_hours"],
                    task_data["urgency_score"],
                    task_data["created_at"],
                    task_data["updated_at"],
                ),
            )
            task_id = int(cursor.lastrowid or 0)
            self._insert_audit(cursor, task_id, "CREATE", audit_details, task_data["created_at"])
            cursor.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
            return dict(cursor.fetchone())

    def get_by_id(self, task_id: int, include_audit: bool = False) -> dict[str, Any] | None:
        with self.db.connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
            row = cursor.fetchone()
            if not row:
                return None
            task = dict(row)
            if include_audit:
                cursor.execute(
                    "SELECT * FROM audit_logs WHERE task_id = ? ORDER BY id ASC",
                    (task_id,),
                )
                task["audit_logs"] = [dict(r) for r in cursor.fetchall()]
            return task

    def update(self, task_id: int, task_data: dict[str, Any], audit_details: str) -> dict[str, Any]:
        with self.db.connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                UPDATE tasks SET
                    title = ?, description = ?, status = ?, priority = ?, category = ?,
                    assignee = ?, due_date = ?, estimated_hours = ?, actual_hours = ?,
                    urgency_score = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    task_data["title"],
                    task_data["description"],
                    task_data["status"],
                    task_data["priority"],
                    task_data["category"],
                    task_data["assignee"],
                    task_data["due_date"],
                    task_data["estimated_hours"],
                    task_data["actual_hours"],
                    task_data["urgency_score"],
                    task_data["updated_at"],
                    task_id,
                ),
            )
            self._insert_audit(cursor, task_id, "UPDATE", audit_details, task_data["updated_at"])
            cursor.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
            return dict(cursor.fetchone())

    def delete(self, task_id: int) -> bool:
        with self.db.connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM tasks WHERE id = ?", (task_id,))
            if not cursor.fetchone():
                return False
            cursor.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            cursor.execute("DELETE FROM audit_logs WHERE task_id = ?", (task_id,))
            return True

    def list_tasks(self, filters: TaskFilter) -> list[dict[str, Any]]:
        clauses: list[str] = ["1=1"]
        params: list[Any] = []

        exact_filters = {
            "status": filters.status,
            "priority": filters.priority,
            "category": filters.category,
            "assignee": filters.assignee,
        }
        for column, value in exact_filters.items():
            if value:
                clauses.append(f"{column} = ?")
                params.append(value)

        if filters.search:
            clauses.append("(title LIKE ? OR description LIKE ?)")
            pattern = f"%{filters.search}%"
            params.extend([pattern, pattern])

        order_clause = SORT_CLAUSES.get(filters.sort_by or "", DEFAULT_SORT_CLAUSE)
        query = f"SELECT * FROM tasks WHERE {' AND '.join(clauses)} {order_clause}"

        with self.db.connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, tuple(params))
            return [dict(r) for r in cursor.fetchall()]

    @staticmethod
    def _insert_audit(cursor: Any, task_id: int, action: str, details: str, timestamp: str) -> None:
        cursor.execute(
            "INSERT INTO audit_logs (task_id, action, details, created_at) VALUES (?, ?, ?, ?)",
            (task_id, action, details, timestamp),
        )
