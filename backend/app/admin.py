import hashlib
import hmac
import secrets


def hash_password(password):
    salt = secrets.token_hex(16)

    hashed = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        salt.encode(),
        310000
    )

    return f"{salt}${hashed.hex()}"


def verify_password(password, stored_hash):
    try:
        salt, saved_hash = stored_hash.split("$")

        hashed = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode(),
            salt.encode(),
            310000
        )

        return hmac.compare_digest(hashed.hex(), saved_hash)

    except (ValueError, TypeError):
        return False

from app.database import get_connection


def create_admin(username, password):
    password_hash = hash_password(password)

    with get_connection() as conn:
        existing = conn.execute(
            "SELECT id FROM admins WHERE username = ?",
            (username,)
        ).fetchone()

        if existing:
            return False

        conn.execute(
            "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
            (username, password_hash)
        )

        return True
def authenticate_admin(username, password):
    with get_connection() as conn:
        admin = conn.execute(
            "SELECT password_hash FROM admins WHERE username = ?",
            (username,)
        ).fetchone()

    if not admin:
        return False

    return verify_password(password, admin["password_hash"])
