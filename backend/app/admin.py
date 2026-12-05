import hashlib
import hmac
import secrets

from app.database import get_connection

ITERATIONS = 600000
LEGACY_ITERATIONS = 310000


def _derive(password, salt, iterations):
    return hashlib.pbkdf2_hmac(
        "sha256", password.encode(), salt.encode(), iterations
    ).hex()


def hash_password(password):
    salt = secrets.token_hex(16)
    return f"pbkdf2${ITERATIONS}${salt}${_derive(password, salt, ITERATIONS)}"


# Burns the same PBKDF2 time for unknown usernames so timing can't reveal them.
DUMMY_HASH = f"pbkdf2${ITERATIONS}${'0' * 32}${'0' * 64}"


def _parse(stored_hash):
    """Returns (iterations, salt, hex) for new and legacy (salt$hex) formats."""
    parts = stored_hash.split("$")
    if len(parts) == 4 and parts[0] == "pbkdf2":
        return int(parts[1]), parts[2], parts[3]
    if len(parts) == 2:
        return LEGACY_ITERATIONS, parts[0], parts[1]
    raise ValueError("unrecognized hash format")


def verify_password(password, stored_hash):
    try:
        iterations, salt, saved = _parse(stored_hash)
        return hmac.compare_digest(_derive(password, salt, iterations), saved)
    except (ValueError, TypeError, AttributeError):
        return False


def needs_rehash(stored_hash):
    try:
        return _parse(stored_hash)[0] < ITERATIONS
    except (ValueError, TypeError, AttributeError):
        return False


def create_admin(username, password):
    password_hash = hash_password(password)

    with get_connection() as conn:
        existing = conn.execute(
            "SELECT id FROM admins WHERE username = ?", (username,)
        ).fetchone()

        if existing:
            return False

        conn.execute(
            "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
            (username, password_hash),
        )
        return True


def authenticate_admin(username, password):
    with get_connection() as conn:
        admin = conn.execute(
            "SELECT password_hash FROM admins WHERE username = ?", (username,)
        ).fetchone()

    if not admin:
        verify_password(password, DUMMY_HASH)
        return False

    stored = admin["password_hash"]
    if not verify_password(password, stored):
        return False

    # Quietly upgrade old hashes to the stronger setting after a good login.
    if needs_rehash(stored):
        with get_connection() as conn:
            conn.execute(
                "UPDATE admins SET password_hash = ? WHERE username = ?",
                (hash_password(password), username),
            )
    return True
