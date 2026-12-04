import secrets
import time
import threading

sessions = {}

SESSION_DURATION = 1800
CLEANUP_INTERVAL = 300

_lock = threading.Lock()


def cleanup_sessions():
    now = time.time()

    with _lock:
        expired = [
            token for token, session in sessions.items()
            if now > session["expires"]
        ]

        for token in expired:
            sessions.pop(token, None)


def create_session(username):
    cleanup_sessions()

    token = secrets.token_urlsafe(32)

    with _lock:
        sessions[token] = {
            "username": username,
            "expires": time.time() + SESSION_DURATION
        }

    return token


def verify_session(token):
    if not token or not isinstance(token, str):
        return None

    with _lock:
        session = sessions.get(token)

        if not session:
            return None

        if time.time() > session["expires"]:
            sessions.pop(token, None)
            return None

        session["expires"] = time.time() + SESSION_DURATION

        return session["username"]


def delete_session(token):
    if not token:
        return

    with _lock:
        sessions.pop(token, None)
