from app.database import get_connection, initialize_database, DATABASE_URL

initialize_database()
print("Backend:", "PostgreSQL" if DATABASE_URL else "SQLite")

with get_connection() as conn:
    cur = conn.execute(
        "INSERT INTO posts (title, content, published) VALUES (?, ?, ?)",
        ("adapter-test", "body", 0),
    )
    pid = cur.lastrowid
    assert isinstance(pid, int), f"lastrowid bad: {pid!r}"
    print("insert + lastrowid:", pid)

with get_connection() as conn:
    row = conn.execute("SELECT * FROM posts WHERE id = ?", (pid,)).fetchone()
    assert row["title"] == "adapter-test"
    assert dict(row)["published"] == 0
    print("select + dict row: ok")

with get_connection() as conn:
    conn.execute("UPDATE posts SET published = ? WHERE id = ?", (1, pid))
with get_connection() as conn:
    row = conn.execute("SELECT published FROM posts WHERE id = ?", (pid,)).fetchone()
    assert row["published"] == 1
    print("update: ok")

try:
    with get_connection() as conn:
        conn.execute("UPDATE posts SET title = ? WHERE id = ?", ("SHOULD-ROLL-BACK", pid))
        raise RuntimeError("force rollback")
except RuntimeError:
    pass
with get_connection() as conn:
    row = conn.execute("SELECT title FROM posts WHERE id = ?", (pid,)).fetchone()
    assert row["title"] == "adapter-test", "rollback failed"
    print("rollback: ok")

with get_connection() as conn:
    cur = conn.execute("DELETE FROM posts WHERE id = ?", (pid,))
    assert cur.rowcount == 1
    cur = conn.execute("DELETE FROM posts WHERE id = ?", (pid,))
    assert cur.rowcount == 0
    print("delete + rowcount: ok")

print("ALL ADAPTER CHECKS PASSED")
