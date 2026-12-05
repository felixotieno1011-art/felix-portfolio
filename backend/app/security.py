import hashlib
import secrets
import time

from app.database import get_connection

SESSION_DURATION = 1800
SESSION_MAX_AGE = 12 * 3600
LOGIN_WINDOW = 15 * 60
MAX_LOGIN_ATTEMPTS = 5


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(username):
    token = secrets.token_urlsafe(32)
    now = time.time()
    with get_connection() as conn:
        conn.execute("DELETE FROM sessions WHERE expires < ?", (now,))
        conn.execute(
            "INSERT INTO sessions (token_hash, username, expires, created) VALUES (?, ?, ?, ?)",
            (_hash(token), username, now + SESSION_DURATION, now),
        )
    return token


def verify_session(token):
    if not token or not isinstance(token, str):
        return None
    now = time.time()
    th = _hash(token)
    with get_connection() as conn:
        row = conn.execute(
            "SELECT username, expires, created FROM sessions WHERE token_hash = ?", (th,)
        ).fetchone()
        if not row:
            return None
        started = row["created"] or 0
        if now > row["expires"] or (started and now - started > SESSION_MAX_AGE):
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", (th,))
            return None
        if row["expires"] - now < SESSION_DURATION - 60:
            conn.execute(
                "UPDATE sessions SET expires = ? WHERE token_hash = ?",
                (now + SESSION_DURATION, th),
            )
        return row["username"]


def delete_session(token):
    if not token or not isinstance(token, str):
        return
    with get_connection() as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (_hash(token),))


def login_is_limited(ip):
    cutoff = time.time() - LOGIN_WINDOW
    with get_connection() as conn:
        conn.execute("DELETE FROM login_attempts WHERE created < ?", (cutoff,))
        row = conn.execute(
            "SELECT COUNT(*) AS n FROM login_attempts WHERE ip = ?", (ip,)
        ).fetchone()
    return row["n"] >= MAX_LOGIN_ATTEMPTS


def record_failed_login(ip):
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO login_attempts (ip, created) VALUES (?, ?)",
            (ip, time.time()),
        )


def clear_login_attempts(ip):
    with get_connection() as conn:
        conn.execute("DELETE FROM login_attempts WHERE ip = ?", (ip,))
