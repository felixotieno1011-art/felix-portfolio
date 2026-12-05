import os
import sqlite3
import sys

import psycopg
from psycopg.rows import dict_row

# Data tables only. sessions, login_attempts and rate_events are temporary,
# so they are not copied (everyone just signs in again).
TABLES = {
    "projects": ["id", "title", "description", "technologies", "github_url",
                 "image_url", "published", "featured", "created_at"],
    "posts": ["id", "title", "content", "published", "created_at"],
    "messages": ["id", "name", "email", "message", "is_read", "ip", "created_at"],
    "admins": ["id", "username", "password_hash", "created_at"],
    "profile_items": ["id", "kind", "title", "subtitle", "details", "sort_order"],
}

src_path = sys.argv[1] if len(sys.argv) > 1 else "portfolio.db"
wipe = "--wipe" in sys.argv
url = os.environ.get("DATABASE_URL")
if not url:
    sys.exit("Set DATABASE_URL first")
if not os.path.exists(src_path):
    sys.exit(f"SQLite file not found: {src_path}")

src = sqlite3.connect(f"file:{src_path}?mode=ro", uri=True)
src.row_factory = sqlite3.Row


def source_columns(table):
    have = {r["name"] for r in src.execute(f"PRAGMA table_info({table})")}
    return [c for c in TABLES[table] if c in have]


from app.database import initialize_database
initialize_database()

with psycopg.connect(url, row_factory=dict_row) as pg:
    for t in TABLES:
        n = pg.execute(f"SELECT COUNT(*) AS n FROM {t}").fetchone()["n"]
        if n and not wipe:
            sys.exit(f"Target table '{t}' already has {n} rows. "
                     f"Refusing to continue (use --wipe only on a test DB).")
    if wipe:
        for t in TABLES:
            pg.execute(f"TRUNCATE {t} RESTART IDENTITY")

    for t in TABLES:
        cols = source_columns(t)
        if not cols:
            print(f"skipped {t} (not in SQLite file)")
            continue
        rows = src.execute(f"SELECT {', '.join(cols)} FROM {t}").fetchall()
        ph = ", ".join(["%s"] * len(cols))
        for r in rows:
            pg.execute(
                f"INSERT INTO {t} ({', '.join(cols)}) VALUES ({ph})",
                tuple(r[c] for c in cols),
            )
        pg.execute(
            f"SELECT setval(pg_get_serial_sequence('{t}','id'), "
            f"COALESCE((SELECT MAX(id) FROM {t}), 1), "
            f"(SELECT MAX(id) FROM {t}) IS NOT NULL)"
        )
        print(f"copied {len(rows):>3} rows -> {t}")

bad = False
with psycopg.connect(url, row_factory=dict_row) as pg:
    for t in TABLES:
        cols = source_columns(t)
        if not cols:
            continue
        s_rows = src.execute(f"SELECT {', '.join(cols)} FROM {t} ORDER BY id").fetchall()
        p_rows = pg.execute(f"SELECT {', '.join(cols)} FROM {t} ORDER BY id").fetchall()
        same = len(s_rows) == len(p_rows) and all(
            all(str(a[c]) == str(b[c]) for c in cols if c != "created_at")
            for a, b in zip(s_rows, p_rows)
        )
        print(("OK   " if same else "FAIL ") + f"{t}: sqlite={len(s_rows)} postgres={len(p_rows)}")
        bad = bad or not same

sys.exit("VERIFY FAILED" if bad else "MIGRATION VERIFIED")
