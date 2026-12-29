"""Two-factor codes (TOTP, RFC 6238), as used by authenticator apps.
Switched on by setting TOTP_SECRET. Remove the variable to switch it off."""
import base64
import hashlib
import hmac
import os
import re
import struct
import time

from app.database import get_connection


def code_at(secret, step):
    clean = secret.replace(" ", "").upper()
    key = base64.b32decode(clean + "=" * (-len(clean) % 8))
    digest = hmac.new(key, struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    number = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return f"{number % 1000000:06d}"


def second_factor_ok(code):
    secret = os.environ.get("TOTP_SECRET", "").strip()
    if not secret:
        return True
    code = str(code or "").replace(" ", "")
    if not re.fullmatch(r"[0-9]{6}", code):
        return False
    now = int(time.time() // 30)
    for step in (now - 1, now, now + 1):      # allow for a slightly wrong phone clock
        if hmac.compare_digest(code_at(secret, step), code):
            key = f"totp:{step}"
            with get_connection() as conn:
                if conn.execute("SELECT id FROM rate_events WHERE key = ?", (key,)).fetchone():
                    return False              # each code works once
                conn.execute("INSERT INTO rate_events (key, created) VALUES (?, ?)", (key, time.time()))
            return True
    return False
