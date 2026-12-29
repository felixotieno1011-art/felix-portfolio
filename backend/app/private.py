"""Private data, all under /api/private/. One login check covers every route."""
import os
import re
from datetime import date
from urllib.parse import urlparse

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


# Ideas and learning share one table; the first status is the default.
STATUSES = {
    "ideas": ("new", "exploring", "built", "dropped"),
    "learning": ("planned", "learning", "done"),
    "links": ("saved",),
}


def items(h, method, kind, has_id, rid, data):
    with get_connection() as conn:
        if method == "GET" and not has_id:
            rows = conn.execute("SELECT * FROM items WHERE kind = ? ORDER BY id DESC", (kind,)).fetchall()
            return reply(h, [dict(r) for r in rows])

        existing = None
        if has_id:
            existing = conn.execute("SELECT * FROM items WHERE id = ? AND kind = ?", (rid, kind)).fetchone()
            if not existing:
                return reply(h, {"error": "Item not found"}, 404)

        if method == "DELETE" and existing:
            conn.execute("DELETE FROM items WHERE id = ?", (rid,))
            return reply(h, {"success": True})

        if (method == "POST" and not has_id) or (method == "PUT" and existing):
            old = existing or {"title": "", "notes": "", "url": "", "status": STATUSES[kind][0]}
            title = str(data.get("title", old["title"]) or "").strip()
            notes = str(data.get("notes", old["notes"]) or "").strip()
            status = str(data.get("status", old["status"]))
            if not title or len(title) > 200:
                return reply(h, {"error": "A title of 200 characters or fewer is needed"}, 400)
            if len(notes) > 5000:
                return reply(h, {"error": "Notes must be 5,000 characters or fewer"}, 400)
            if status not in STATUSES[kind]:
                return reply(h, {"error": "Unknown status"}, 400)
            url = ""
            if kind == "links":
                url = str(data.get("url", old["url"]) or "").strip()
                if (len(url) > 2000 or any(c.isspace() for c in url)
                        or not url.startswith("https://") or not urlparse(url).netloc):
                    return reply(h, {"error": "Link must be a full https:// address"}, 400)
            if existing:
                conn.execute("UPDATE items SET title = ?, notes = ?, status = ?, url = ? WHERE id = ?",
                             (title, notes, status, url, rid))
                return reply(h, {"success": True})
            cur = conn.execute("INSERT INTO items (kind, title, notes, status, url) VALUES (?, ?, ?, ?, ?)",
                               (kind, title, notes, status, url))
            return reply(h, {"success": True, "id": cur.lastrowid}, 201)

    return reply(h, {"error": "Not found"}, 404)


# Journal text is encrypted before it reaches the database. The key lives only in
# JOURNAL_KEY. Without that exact key, old entries cannot be read.
def journal(h, method, has_id, rid, data):
    try:
        from cryptography.fernet import Fernet, InvalidToken
        cipher = Fernet(os.environ.get("JOURNAL_KEY", "").strip())
    except (ImportError, ValueError):
        return reply(h, {"error": "Journal is off: JOURNAL_KEY is missing or not valid"}, 503)

    def unlock(token):
        try:
            return cipher.decrypt(token.encode()).decode()
        except InvalidToken:
            return None

    with get_connection() as conn:
        if method == "GET" and not has_id:
            rows = conn.execute("SELECT * FROM journal ORDER BY entry_date DESC, id DESC").fetchall()
            return reply(h, [{"id": r["id"], "entry_date": r["entry_date"], "body": unlock(r["body"])}
                             for r in rows])

        existing = None
        if has_id:
            existing = conn.execute("SELECT * FROM journal WHERE id = ?", (rid,)).fetchone()
            if not existing:
                return reply(h, {"error": "Entry not found"}, 404)

        if method == "DELETE" and existing:
            conn.execute("DELETE FROM journal WHERE id = ?", (rid,))
            return reply(h, {"success": True})

        if (method == "POST" and not has_id) or (method == "PUT" and existing):
            day = str(data.get("entry_date") or "")
            body = str(data.get("body") or "").strip()
            try:
                if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day):
                    raise ValueError
                date.fromisoformat(day)
            except ValueError:
                return reply(h, {"error": "Choose a valid date"}, 400)
            if not body or len(body) > 20000:
                return reply(h, {"error": "Write between 1 and 20,000 characters"}, 400)
            locked = cipher.encrypt(body.encode()).decode()
            if existing:
                # never overwrite text that the current key cannot read
                if unlock(existing["body"]) is None:
                    return reply(h, {"error": "This entry was locked with a different key"}, 409)
                conn.execute("UPDATE journal SET entry_date = ?, body = ? WHERE id = ?", (day, locked, rid))
                return reply(h, {"success": True})
            cur = conn.execute("INSERT INTO journal (entry_date, body) VALUES (?, ?)", (day, locked))
            return reply(h, {"success": True, "id": cur.lastrowid}, 201)

    return reply(h, {"error": "Not found"}, 404)


def handle(h, method, path, rid=None, data=None):
    if not h.get_admin():
        return reply(h, {"error": "Unauthorized"}, 401)

    match = re.fullmatch(r"/api/private/(ideas|learning|links)(/[0-9]+)?", path)
    if match:
        return items(h, method, match.group(1), bool(match.group(2)), rid, data)

    match = re.fullmatch(r"/api/private/journal(/[0-9]+)?", path)
    if match:
        return journal(h, method, bool(match.group(1)), rid, data)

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
