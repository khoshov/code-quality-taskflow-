import os
import sqlite3
import datetime
from typing import Optional
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse

app = FastAPI(title="TaskFlow MVP API")

DB_PATH = os.environ.get("TASKFLOW_DB", "tasks_mvp.db")


class TaskManagerGod:
    def __init__(self, db_path: str = None):
        self.db_path = db_path or os.environ.get("TASKFLOW_DB", DB_PATH)
        self.init_db()

    def init_db(self):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT,
                description TEXT,
                status TEXT,
                priority TEXT,
                category TEXT,
                assignee TEXT,
                due_date TEXT,
                estimated_hours REAL,
                actual_hours REAL,
                urgency_score INTEGER,
                created_at TEXT,
                updated_at TEXT
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER,
                action TEXT,
                details TEXT,
                created_at TEXT
            )
            """
        )
        conn.commit()
        conn.close()

    def process_and_create_task(self, data: dict):
        # Long method with high cyclomatic complexity, magic numbers, deep nesting
        title = data.get("title")
        description = data.get("description", "")
        status = data.get("status", "todo")
        priority = data.get("priority", "medium")
        category = data.get("category", "general")
        assignee = data.get("assignee", "")
        due_date = data.get("due_date", "")
        estimated_hours = data.get("estimated_hours", 1.0)
        actual_hours = data.get("actual_hours", 0.0)

        if not title:
            raise HTTPException(status_code=400, detail="Title is required")
        if len(title.strip()) < 3:
            raise HTTPException(status_code=400, detail="Title too short")
        if len(title) > 120:
            raise HTTPException(status_code=400, detail="Title too long")

        if status not in ["todo", "in_progress", "review", "done", "blocked"]:
            raise HTTPException(status_code=400, detail="Invalid status")

        if priority not in ["low", "medium", "high", "critical"]:
            raise HTTPException(status_code=400, detail="Invalid priority")

        if category not in ["bug", "feature", "devops", "security", "docs", "general"]:
            category = "general"

        if estimated_hours is None or estimated_hours < 0:
            raise HTTPException(status_code=400, detail="Invalid estimated_hours")
        if estimated_hours > 500:
            raise HTTPException(status_code=400, detail="Estimated hours cannot exceed 500")

        # Calculate urgency score with complex nested rules and magic numbers
        score = 10
        if priority == "critical":
            score += 50
            if category == "security":
                score += 30
            elif category == "bug":
                score += 20
            elif category == "devops":
                score += 15
            else:
                score += 5
        elif priority == "high":
            score += 35
            if category == "security":
                score += 25
            elif category == "bug":
                score += 15
            elif category == "feature":
                score += 10
        elif priority == "medium":
            score += 20
            if category == "bug":
                score += 10
            elif category == "security":
                score += 15
        else:
            score += 5
            if category == "docs":
                score -= 2

        if due_date:
            try:
                due_dt = datetime.date.fromisoformat(due_date)
                today = datetime.date.today()
                days_left = (due_dt - today).days
                if days_left < 0:
                    score += 40
                elif days_left == 0:
                    score += 30
                elif days_left <= 2:
                    score += 20
                elif days_left <= 7:
                    score += 10
                elif days_left > 30:
                    score -= 5
            except Exception:
                raise HTTPException(status_code=400, detail="Invalid due_date format, expected YYYY-MM-DD")

        if estimated_hours > 40:
            score += 12
        elif estimated_hours > 16:
            score += 6

        if status == "blocked":
            score += 15
        elif status == "done":
            score = 0

        if score > 100:
            score = 100
        if score < 0:
            score = 0

        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute(
            """
            INSERT INTO tasks (
                title, description, status, priority, category, assignee,
                due_date, estimated_hours, actual_hours, urgency_score, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                title.strip(),
                description,
                status,
                priority,
                category,
                assignee,
                due_date,
                float(estimated_hours),
                float(actual_hours),
                score,
                now,
                now,
            ),
        )
        task_id = c.lastrowid
        c.execute(
            "INSERT INTO audit_logs (task_id, action, details, created_at) VALUES (?, ?, ?, ?)",
            (task_id, "CREATE", f"Created task '{title.strip()}' with urgency {score}", now),
        )
        conn.commit()
        c.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
        row = dict(c.fetchone())
        conn.close()
        return row

    def update_task_all_in_one(self, task_id: int, data: dict):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
        existing = c.fetchone()
        if not existing:
            conn.close()
            raise HTTPException(status_code=404, detail="Task not found")

        task = dict(existing)
        old_status = task["status"]

        title = data.get("title", task["title"])
        description = data.get("description", task["description"])
        status = data.get("status", task["status"])
        priority = data.get("priority", task["priority"])
        category = data.get("category", task["category"])
        assignee = data.get("assignee", task["assignee"])
        due_date = data.get("due_date", task["due_date"])
        estimated_hours = data.get("estimated_hours", task["estimated_hours"])
        actual_hours = data.get("actual_hours", task["actual_hours"])

        if not title or len(title.strip()) < 3:
            conn.close()
            raise HTTPException(status_code=400, detail="Title too short")

        if status not in ["todo", "in_progress", "review", "done", "blocked"]:
            conn.close()
            raise HTTPException(status_code=400, detail="Invalid status")

        # Transition rules mixed right into DB & HTTP handler
        if old_status == "done" and status != "done":
            if priority != "critical":
                conn.close()
                raise HTTPException(
                    status_code=400,
                    detail="Cannot reopen completed task unless priority is critical",
                )

        if status == "review" and not assignee:
            conn.close()
            raise HTTPException(
                status_code=400,
                detail="Cannot move task to review without an assignee",
            )

        if priority not in ["low", "medium", "high", "critical"]:
            conn.close()
            raise HTTPException(status_code=400, detail="Invalid priority")

        # Duplicate urgency calculation (DRY violation!)
        score = 10
        if priority == "critical":
            score += 50
            if category == "security":
                score += 30
            elif category == "bug":
                score += 20
            elif category == "devops":
                score += 15
            else:
                score += 5
        elif priority == "high":
            score += 35
            if category == "security":
                score += 25
            elif category == "bug":
                score += 15
            elif category == "feature":
                score += 10
        elif priority == "medium":
            score += 20
            if category == "bug":
                score += 10
            elif category == "security":
                score += 15
        else:
            score += 5
            if category == "docs":
                score -= 2

        if due_date:
            try:
                due_dt = datetime.date.fromisoformat(due_date)
                today = datetime.date.today()
                days_left = (due_dt - today).days
                if days_left < 0:
                    score += 40
                elif days_left == 0:
                    score += 30
                elif days_left <= 2:
                    score += 20
                elif days_left <= 7:
                    score += 10
                elif days_left > 30:
                    score -= 5
            except Exception:
                conn.close()
                raise HTTPException(status_code=400, detail="Invalid due_date format")

        if estimated_hours > 40:
            score += 12
        elif estimated_hours > 16:
            score += 6

        if status == "blocked":
            score += 15
        elif status == "done":
            score = 0

        if score > 100:
            score = 100
        if score < 0:
            score = 0

        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        c.execute(
            """
            UPDATE tasks SET
                title = ?, description = ?, status = ?, priority = ?, category = ?,
                assignee = ?, due_date = ?, estimated_hours = ?, actual_hours = ?,
                urgency_score = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                title.strip(),
                description,
                status,
                priority,
                category,
                assignee,
                due_date,
                float(estimated_hours),
                float(actual_hours),
                score,
                now,
                task_id,
            ),
        )
        c.execute(
            "INSERT INTO audit_logs (task_id, action, details, created_at) VALUES (?, ?, ?, ?)",
            (task_id, "UPDATE", f"Status {old_status}->{status}, urgency={score}", now),
        )
        conn.commit()
        c.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
        updated = dict(c.fetchone())
        conn.close()
        return updated

    def query_tasks_and_analytics(
        self,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        category: Optional[str] = None,
        assignee: Optional[str] = None,
        search: Optional[str] = None,
        sort_by: Optional[str] = None,
    ):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()

        query = "SELECT * FROM tasks WHERE 1=1"
        params = []
        if status:
            query += " AND status = ?"
            params.append(status)
        if priority:
            query += " AND priority = ?"
            params.append(priority)
        if category:
            query += " AND category = ?"
            params.append(category)
        if assignee:
            query += " AND assignee = ?"
            params.append(assignee)
        if search:
            query += " AND (title LIKE ? OR description LIKE ?)"
            params.append(f"%{search}%")
            params.append(f"%{search}%")

        if sort_by == "urgency":
            query += " ORDER BY urgency_score DESC"
        elif sort_by == "due_date":
            query += " ORDER BY due_date ASC"
        else:
            query += " ORDER BY id DESC"

        c.execute(query, tuple(params))
        rows = [dict(r) for r in c.fetchall()]
        conn.close()
        return rows

    def generate_big_analytics_report(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute("SELECT * FROM tasks")
        tasks = [dict(r) for r in c.fetchall()]
        conn.close()

        total = len(tasks)
        by_status = {"todo": 0, "in_progress": 0, "review": 0, "done": 0, "blocked": 0}
        by_priority = {"low": 0, "medium": 0, "high": 0, "critical": 0}
        by_category = {}
        overdue_count = 0
        total_est = 0.0
        total_act = 0.0
        high_risk_tasks = []

        today = datetime.date.today()

        for t in tasks:
            st = t.get("status", "todo")
            pr = t.get("priority", "medium")
            cat = t.get("category", "general")
            by_status[st] = by_status.get(st, 0) + 1
            by_priority[pr] = by_priority.get(pr, 0) + 1
            by_category[cat] = by_category.get(cat, 0) + 1

            total_est += float(t.get("estimated_hours") or 0.0)
            total_act += float(t.get("actual_hours") or 0.0)

            if t.get("due_date") and st != "done":
                try:
                    d_dt = datetime.date.fromisoformat(t["due_date"])
                    if d_dt < today:
                        overdue_count += 1
                except Exception:
                    pass

            if t.get("urgency_score", 0) >= 75 and st != "done":
                high_risk_tasks.append(t["id"])

        completion_rate = 0.0
        if total > 0:
            completion_rate = round((by_status.get("done", 0) / total) * 100.0, 2)

        health_status = "healthy"
        if overdue_count > 3 or len(high_risk_tasks) > 5 or by_status.get("blocked", 0) > 2:
            health_status = "critical"
        elif overdue_count > 0 or len(high_risk_tasks) > 2 or by_status.get("blocked", 0) > 0:
            health_status = "warning"

        return {
            "total_tasks": total,
            "by_status": by_status,
            "by_priority": by_priority,
            "by_category": by_category,
            "overdue_count": overdue_count,
            "total_estimated_hours": round(total_est, 2),
            "total_actual_hours": round(total_act, 2),
            "completion_rate": completion_rate,
            "high_risk_task_ids": high_risk_tasks,
            "project_health": health_status,
        }


# Embedded raw HTML/CSS/JS string inside backend file (Mixed Concerns + unsafe innerHTML)
KANBAN_HTML = """<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="UTF-8" />
  <title>TaskFlow Kanban MVP</title>
  <style>
    body { font-family: sans-serif; margin: 20px; background: #f4f5f7; }
    .board { display: flex; gap: 12px; align-items: flex-start; }
    .col { background: #ebecf0; border-radius: 6px; padding: 10px; width: 240px; min-height: 300px; }
    .card { background: #fff; border-radius: 4px; padding: 8px; margin-bottom: 8px; cursor: grab; box-shadow: 0 1px 2px rgba(0,0,0,0.15); }
    form { margin-bottom: 16px; display: flex; gap: 8px; flex-wrap: wrap; }
  </style>
</head>
<body>
  <h1>TaskFlow Kanban MVP</h1>
  <form id="new-task-form">
    <input id="title" placeholder="Task title" required />
    <select id="priority">
      <option value="low">low</option>
      <option value="medium" selected>medium</option>
      <option value="high">high</option>
      <option value="critical">critical</option>
    </select>
    <input id="assignee" placeholder="Assignee" />
    <button type="submit">Add Card</button>
  </form>
  <div class="board" id="board">
    <div class="col" data-status="todo"><h3>To Do</h3><div class="cards"></div></div>
    <div class="col" data-status="in_progress"><h3>In Progress</h3><div class="cards"></div></div>
    <div class="col" data-status="review"><h3>Review</h3><div class="cards"></div></div>
    <div class="col" data-status="done"><h3>Done</h3><div class="cards"></div></div>
    <div class="col" data-status="blocked"><h3>Blocked</h3><div class="cards"></div></div>
  </div>
  <script>
    async function loadTasks() {
      const res = await fetch('/tasks');
      const tasks = await res.json();
      document.querySelectorAll('.cards').forEach(c => c.innerHTML = '');
      tasks.forEach(t => {
        const col = document.querySelector(`.col[data-status="${t.status}"] .cards`);
        if (!col) return;
        const card = document.createElement('div');
        card.className = 'card';
        card.draggable = true;
        // Intentional DOM-XSS smell for Stage 2 Code Review
        card.innerHTML = `<b>${t.title}</b><div>${t.priority} | score: ${t.urgency_score}</div><small>${t.assignee || 'unassigned'}</small>`;
        card.ondragstart = (e) => e.dataTransfer.setData('text/plain', t.id);
        col.appendChild(card);
      });
    }
    document.querySelectorAll('.col').forEach(col => {
      col.ondragover = (e) => e.preventDefault();
      col.ondrop = async (e) => {
        e.preventDefault();
        const id = e.dataTransfer.getData('text/plain');
        const status = col.dataset.status;
        const resp = await fetch(`/tasks/${id}`, {
          method: 'PUT',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({status})
        });
        if (!resp.ok) { const err = await resp.json(); alert(err.detail); }
        loadTasks();
      };
    });
    document.getElementById('new-task-form').onsubmit = async (e) => {
      e.preventDefault();
      await fetch('/tasks', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
          title: document.getElementById('title').value,
          priority: document.getElementById('priority').value,
          assignee: document.getElementById('assignee').value
        })
      });
      e.target.reset();
      loadTasks();
    };
    loadTasks();
  </script>
</body>
</html>"""


def get_manager() -> TaskManagerGod:
    return TaskManagerGod(os.environ.get("TASKFLOW_DB", DB_PATH))


@app.get("/", response_class=HTMLResponse)
def kanban_board():
    return KANBAN_HTML


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "TaskFlow API"}


@app.post("/tasks", status_code=201)
async def create_task(request: Request):
    data = await request.json()
    mgr = get_manager()
    return mgr.process_and_create_task(data)


@app.get("/tasks")
def list_tasks(
    status: Optional[str] = None,
    priority: Optional[str] = None,
    category: Optional[str] = None,
    assignee: Optional[str] = None,
    search: Optional[str] = None,
    sort_by: Optional[str] = None,
):
    mgr = get_manager()
    return mgr.query_tasks_and_analytics(status, priority, category, assignee, search, sort_by)


@app.get("/tasks/analytics/summary")
def get_analytics():
    mgr = get_manager()
    return mgr.generate_big_analytics_report()


@app.get("/tasks/{task_id}")
def get_task(task_id: int):
    mgr = get_manager()
    conn = sqlite3.connect(mgr.db_path)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
    row = c.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Task not found")
    task = dict(row)
    c.execute("SELECT * FROM audit_logs WHERE task_id = ? ORDER BY id ASC", (task_id,))
    task["audit_logs"] = [dict(r) for r in c.fetchall()]
    conn.close()
    return task


@app.put("/tasks/{task_id}")
async def update_task(task_id: int, request: Request):
    data = await request.json()
    mgr = get_manager()
    return mgr.update_task_all_in_one(task_id, data)


@app.delete("/tasks/{task_id}")
def delete_task(task_id: int):
    mgr = get_manager()
    conn = sqlite3.connect(mgr.db_path)
    c = conn.cursor()
    c.execute("SELECT id FROM tasks WHERE id = ?", (task_id,))
    if not c.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail="Task not found")
    c.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    c.execute("DELETE FROM audit_logs WHERE task_id = ?", (task_id,))
    conn.commit()
    conn.close()
    return {"deleted": True, "task_id": task_id}
