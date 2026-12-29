"""Private data, all under /api/private/. One login check covers every route."""
import re
from datetime import date

from app.database import get_connection


def reply(h, data, status=200):
    h.send_json(data, status)
    return True


def clean_task(data, existing):
    title = str(data.get("title", existing["title"]) or "").strip()
    due = str(data.get("due_date", existing["due_date"]) or "").strip()
    done = data.get("done", existing["done"])
    if not title or len(title) > 200:
        return "Task needs a title of 200 characters or fewer"
    if due:
        try:
            if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", due):
                raise ValueError
            date.fromisoformat(due)
        except ValueError:
            return "Due date is not a valid date"
    return title, due, 1 if done in (True, 1, "1", "true") else 0


def handle(h, method, path, rid=None, data=None):
    if not h.get_admin():
        return reply(h, {"error": "Unauthorized"}, 401)

    if method == "GET" and path == "/api/private/tasks":
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM tasks ORDER BY done, CASE WHEN due_date = '' THEN 1 ELSE 0 END, due_date, id"
            ).fetchall()
        return reply(h, [dict(r) for r in rows])

    if method == "POST" and path == "/api/private/tasks":
        values = clean_task(data, {"title": "", "due_date": "", "done": 0})
        if isinstance(values, str):
            return reply(h, {"error": values}, 400)
        with get_connection() as conn:
            cur = conn.execute("INSERT INTO tasks (title, due_date, done) VALUES (?, ?, ?)", values)
        return reply(h, {"success": True, "id": cur.lastrowid}, 201)

    if method in ("PUT", "DELETE") and path == f"/api/private/tasks/{rid}":
        with get_connection() as conn:
            existing = conn.execute("SELECT * FROM tasks WHERE id = ?", (rid,)).fetchone()
            if not existing:
                return reply(h, {"error": "Task not found"}, 404)
            if method == "DELETE":
                conn.execute("DELETE FROM tasks WHERE id = ?", (rid,))
            else:
                values = clean_task(data, existing)
                if isinstance(values, str):
                    return reply(h, {"error": values}, 400)
                conn.execute("UPDATE tasks SET title = ?, due_date = ?, done = ? WHERE id = ?",
                             values + (rid,))
        return reply(h, {"success": True})

    return reply(h, {"error": "Not found"}, 404)
