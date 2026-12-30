"""Saves your content to backups/backup-<time>.json (admins and sessions excluded)."""
import json
import time
from pathlib import Path

from app.database import get_connection, initialize_database

TABLES = ["projects", "posts", "messages", "profile_items", "activity_log", "pages", "tasks", "items", "journal", "images"]

initialize_database()
data = {}
with get_connection() as conn:
    for table in TABLES:
        rows = conn.execute(f"SELECT * FROM {table} ORDER BY id").fetchall()
        data[table] = [dict(r) for r in rows]

folder = Path(__file__).resolve().parent.parent / "backups"
folder.mkdir(exist_ok=True)
path = folder / time.strftime("backup-%Y%m%d-%H%M%S.json")
path.write_text(json.dumps(data, default=str, indent=2))
print("Saved", path, {t: len(v) for t, v in data.items()})
