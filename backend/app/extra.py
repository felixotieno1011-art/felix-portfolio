"""Extra features: contact inbox, featured projects, profile editor,
password change, activity log, security alerts and the RSS feed."""
import base64
import json
import os
import re
import time
import urllib.request
from datetime import datetime, timezone
from email.utils import format_datetime
from urllib.parse import urlparse
from xml.sax.saxutils import escape

from app.admin import authenticate_admin, hash_password
from app.database import get_connection
from app.totp import second_factor_ok
from app import blog, private
from app.security import (
    MAX_LOGIN_ATTEMPTS, _hash, clear_login_attempts, create_session,
    login_is_limited, record_failed_login,
)

EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")
CONTACT_LIMIT = 5            # messages per IP per hour
CONTACT_GLOBAL_LIMIT = 30    # messages from everyone per hour
IMAGE_LINE = re.compile(r"(?im)^[ \t]*https://\S+\.(?:png|jpe?g|webp|gif|svg)[ \t]*(?:\|.*)?$")
LOG_RETENTION = 90 * 86400   # keep 90 days of activity


# ---------- small helpers ----------

def bad(h, message, status=400):
    h.send_json({"error": message}, status)
    return True


def unauthorized(h):
    return bad(h, "Unauthorized", 401)


def send_raw(h, body, ctype, status=200, cache="no-store"):
    data = body.encode("utf-8")
    h.send_response(status)
    h.send_header("Content-Type", ctype)
    h.send_header("Content-Length", str(len(data)))
    h.send_header("Cache-Control", cache)
    h.end_headers()
    h.wfile.write(data)


def send_mail(subject, body):
    """Send a plain-text email through Resend. Never raises."""
    key = os.environ.get("RESEND_API_KEY")
    to = os.environ.get("ALERT_EMAIL")
    if not key or not to:
        return False

    sender = os.environ.get("ALERT_FROM", "Portfolio <onboarding@resend.dev>")
    payload = json.dumps({
        "from": sender, "to": [to],
        "subject": subject.replace("\n", " ")[:150], "text": body,
    }).encode()
    req = urllib.request.Request(
        "https://api.resend.com/emails", data=payload, method="POST",
        headers={
            "Authorization": "Bearer " + key,
            "Content-Type": "application/json",
            "User-Agent": "felix-portfolio/1.0",
        },
    )
    try:
        urllib.request.urlopen(req, timeout=5).read()
        return True
    except Exception as exc:
        print("mail failed:", exc)
        return False


def log(username, action, detail, ip):
    try:
        now = time.time()
        with get_connection() as conn:
            conn.execute("DELETE FROM activity_log WHERE created < ?", (now - LOG_RETENTION,))
            conn.execute(
                "INSERT INTO activity_log (created, username, action, detail, ip) VALUES (?, ?, ?, ?, ?)",
                (now, username or "", action, str(detail or "")[:300], ip or ""),
            )
    except Exception as exc:
        print("activity log failed:", exc)


NOUNS = {"posts": "article", "projects": "project", "messages": "message", "profile": "profile item", "images": "photo"}
VERBS = {"POST": "Created", "PUT": "Updated", "DELETE": "Deleted"}


def audit(h, method, path):
    """Log every successful admin write (create/update/delete)."""
    match = re.match(r"^/api/admin/(\w+)(?:/(\d+))?$", path)
    if not match or match.group(1) not in NOUNS:
        return
    user = h.get_admin()
    if not user:
        return

    action = f"{VERBS[method]} {NOUNS[match.group(1)]}"
    rid = match.group(2) or ""
    ip = h.client_ip()
    original = h.send_json

    def wrapped(data, status=200):
        original(data, status)
        if status < 400:
            detail = rid
            if not detail and isinstance(data, dict):
                detail = next((str(data[k]) for k in ("post_id", "project_id", "id") if k in data), "")
            log(user, action, detail, ip)

    h.send_json = wrapped


def clean_url(value):
    value = str(value or "").strip()
    if value and not re.match(r"^https?://", value, re.I):
        return None
    return value


def to_bool(value):
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on")
    return bool(value)


def post_error(title, content):
    if len(title) > 200:
        return "Title must be 200 characters or fewer"
    if len(content) > 100000:
        return "Content must be 100,000 characters or fewer"
    return None


# ---------- projects ----------

def project_values(data, existing=None):
    def pick(key):
        if key in data:
            return data[key]
        return existing[key] if existing else ""

    title = str(pick("title") or "").strip()
    description = str(pick("description") or "").strip()
    if not title or not description:
        return "Title and description are required"
    technologies = str(pick("technologies") or "").strip()
    if len(title) > 200 or len(description) > 5000 or len(technologies) > 500:
        return "Title, description or technologies text is too long"
    github, image = clean_url(pick("github_url")), clean_url(pick("image_url"))
    demo = clean_url(pick("demo_url"))
    if github is None or image is None or demo is None:
        return "URLs must start with http:// or https://"
    if len(github) > 500 or len(image) > 500 or len(demo) > 500:
        return "URLs are too long"
    details = str(pick("details") or "").strip()
    if len(details) > 3000:
        return "More details is too long"
    featured = data["featured"] if "featured" in data else (existing["featured"] if existing else 0)
    published = data["published"] if "published" in data else (existing["published"] if existing else 0)
    try:
        order = int(pick("sort_order") or 0)
    except (TypeError, ValueError):
        return "Order must be a whole number"
    if not 0 <= order <= 9999:
        return "Order must be between 0 and 9999"
    return (title, description, str(pick("technologies") or "").strip(),
            github, image, int(to_bool(published)), int(to_bool(featured)), demo, order, details)


def free_number(conn, order, old_order=0, skip_id=0):
    """Give any other project holding this number the old one, or the next free one."""
    if not order:  # 0 means no position chosen
        return
    others = conn.execute("SELECT id FROM projects WHERE sort_order = ? AND id != ?",
                          (order, skip_id)).fetchall()
    for i, other in enumerate(others):
        if i == 0 and old_order and old_order != order:
            new = old_order
        else:
            top = conn.execute("SELECT MAX(sort_order) AS n FROM projects").fetchone()["n"]
            new = max(top or 0, order) + 1
        conn.execute("UPDATE projects SET sort_order = ? WHERE id = ?", (new, other["id"]))


def create_project(h, data):
    if not h.get_admin():
        return unauthorized(h)
    values = project_values(data)
    if isinstance(values, str):
        return bad(h, values)
    with get_connection() as conn:
        free_number(conn, values[8])
        cur = conn.execute(
            "INSERT INTO projects (title, description, technologies, github_url, image_url, published, featured, demo_url, sort_order, details) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", values)
    h.send_json({"success": True, "project_id": cur.lastrowid, "message": "Project created"}, 201)
    return True


def update_project(h, rid, data):
    with get_connection() as conn:
        existing = conn.execute("SELECT * FROM projects WHERE id = ?", (rid,)).fetchone()
        if not existing:
            return bad(h, "Project not found", 404)
        values = project_values(data, existing)
        if isinstance(values, str):
            return bad(h, values)
        free_number(conn, values[8], existing["sort_order"] or 0, rid)
        conn.execute(
            "UPDATE projects SET title = ?, description = ?, technologies = ?, github_url = ?, "
            "image_url = ?, published = ?, featured = ?, demo_url = ?, sort_order = ?, details = ? WHERE id = ?", values + (rid,))
    h.send_json({"success": True, "message": "Project updated"})
    return True


# ---------- photos uploaded from the admin page ----------

MAX_IMAGE_BYTES = 600 * 1024
MAX_IMAGES = 100


def create_image(h, data):
    if not h.get_admin():
        return unauthorized(h)
    try:
        raw = base64.b64decode(str(data.get("data", "")), validate=True)
    except ValueError:
        return bad(h, "Invalid photo data")
    if not raw.startswith(b"\xff\xd8\xff"):
        return bad(h, "Only JPEG photos are accepted")
    if len(raw) > MAX_IMAGE_BYTES:
        return bad(h, "Photo is too large")
    with get_connection() as conn:
        if conn.execute("SELECT COUNT(*) AS n FROM images").fetchone()["n"] >= MAX_IMAGES:
            return bad(h, "Photo limit reached. Delete some old photos first.")
        cur = conn.execute("INSERT INTO images (data) VALUES (?)", (base64.b64encode(raw).decode(),))
    h.send_json({"success": True, "id": cur.lastrowid,
                 "url": f"{base_url(h)}/api/images/{cur.lastrowid}.jpg"}, 201)
    return True


def serve_image(h, rid):
    with get_connection() as conn:
        row = conn.execute("SELECT data FROM images WHERE id = ?", (rid,)).fetchone()
    if not row:
        return bad(h, "Not found", 404)
    body = base64.b64decode(row["data"])
    h.send_response(200)
    h.send_header("Content-Type", "image/jpeg")
    h.send_header("X-Content-Type-Options", "nosniff")
    h.send_header("Content-Length", str(len(body)))
    h.send_header("Cache-Control", "public, max-age=86400, s-maxage=86400")
    h.end_headers()
    h.wfile.write(body)
    return True


# ---------- profile (skills + experience) ----------

def profile_values(data, existing=None):
    def pick(key, default=""):
        if key in data:
            return data[key]
        return existing[key] if existing else default

    kind = str(pick("kind")).strip()
    title = str(pick("title") or "").strip()
    if kind not in ("skill", "experience"):
        return "Type must be skill or experience"
    if not title:
        return "Title is required"
    subtitle = str(pick("subtitle") or "").strip()
    details = str(pick("details") or "").strip()
    if len(title) > 150 or len(subtitle) > 200 or len(details) > 2000:
        return "Text is too long"
    try:
        order = int(pick("sort_order", 0) or 0)
    except (TypeError, ValueError):
        return "Order must be a number"
    return (kind, title, subtitle, details, order)


def create_profile(h, data):
    if not h.get_admin():
        return unauthorized(h)
    values = profile_values(data)
    if isinstance(values, str):
        return bad(h, values)
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO profile_items (kind, title, subtitle, details, sort_order) VALUES (?, ?, ?, ?, ?)", values)
    h.send_json({"success": True, "id": cur.lastrowid}, 201)
    return True


def update_profile(h, rid, data):
    with get_connection() as conn:
        existing = conn.execute("SELECT * FROM profile_items WHERE id = ?", (rid,)).fetchone()
        if not existing:
            return bad(h, "Item not found", 404)
        values = profile_values(data, existing)
        if isinstance(values, str):
            return bad(h, values)
        conn.execute(
            "UPDATE profile_items SET kind = ?, title = ?, subtitle = ?, details = ?, sort_order = ? WHERE id = ?",
            values + (rid,))
    h.send_json({"success": True})
    return True


# ---------- Now page ----------

def now_page():
    with get_connection() as conn:
        row = conn.execute("SELECT content, updated_at FROM pages WHERE slug = 'now'").fetchone()
    return dict(row) if row else {"content": "", "updated_at": None}


def save_now(h, data):
    user = h.get_admin()
    if not user:
        return unauthorized(h)
    content = str(data.get("content", "")).strip()
    if len(content) > 5000:
        return bad(h, "Now page must be 5,000 characters or fewer")
    # Saving the same text again does not move the "last updated" date.
    if content != now_page()["content"]:
        with get_connection() as conn:
            if conn.execute("SELECT id FROM pages WHERE slug = 'now'").fetchone():
                conn.execute(
                    "UPDATE pages SET content = ?, updated_at = CURRENT_TIMESTAMP WHERE slug = 'now'",
                    (content,))
            else:
                conn.execute("INSERT INTO pages (slug, content) VALUES ('now', ?)", (content,))
        log(user, "Updated Now page", "", h.client_ip())
    h.send_json({"success": True})
    return True


# ---------- contact form / inbox ----------

def contact(h, data):
    if str(data.get("website", "")).strip():      # honeypot: bots fill this in
        h.send_json({"success": True})
        return True

    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip()
    message = str(data.get("message", "")).strip()
    if not name or len(name) > 100:
        return bad(h, "Please enter your name (100 characters max).")
    if not EMAIL_RE.match(email) or len(email) > 200:
        return bad(h, "Please enter a valid email address.")
    if len(message) < 10 or len(message) > 3000:
        return bad(h, "Message must be between 10 and 3000 characters.")

    if len(re.findall(r"https?://", message, re.I)) > 2:
        return bad(h, "Please remove extra links from your message.")

    ip = h.client_ip()
    key = "contact:" + ip
    now = time.time()
    with get_connection() as conn:
        conn.execute("DELETE FROM rate_events WHERE created < ?", (now - 3600,))
        count = conn.execute("SELECT COUNT(*) AS n FROM rate_events WHERE key = ?", (key,)).fetchone()["n"]
        if count >= CONTACT_LIMIT:
            return bad(h, "Too many messages. Please try again later.", 429)
        total = conn.execute("SELECT COUNT(*) AS n FROM rate_events WHERE key = 'contact:all'").fetchone()["n"]
        if total >= CONTACT_GLOBAL_LIMIT:
            return bad(h, "Too many messages. Please try again later.", 429)
        conn.execute("INSERT INTO rate_events (key, created) VALUES (?, ?)", (key, now))
        conn.execute("INSERT INTO rate_events (key, created) VALUES ('contact:all', ?)", (now,))
        conn.execute("INSERT INTO messages (name, email, message, ip) VALUES (?, ?, ?, ?)",
                     (name, email, message, ip))

    send_mail("Portfolio message from " + name[:60], f"From: {name} <{email}>\n\n{message}")
    h.send_json({"success": True, "message": "Thanks! Your message was sent."}, 201)
    return True


# ---------- login, logout, password ----------

def login(h, data):
    ip = h.client_ip()
    if login_is_limited(ip):
        return bad(h, "Too many failed attempts. Try again in 15 minutes.", 429)

    username = str(data.get("username", ""))
    password = str(data.get("password", ""))

    if authenticate_admin(username, password) and second_factor_ok(data.get("code")):
        with get_connection() as conn:
            any_prior = conn.execute("SELECT 1 FROM activity_log WHERE action = 'Login' LIMIT 1").fetchone()
            same_ip = conn.execute("SELECT 1 FROM activity_log WHERE action = 'Login' AND ip = ? LIMIT 1", (ip,)).fetchone()
        clear_login_attempts(ip)
        token = create_session(username)
        log(username, "Login", "", ip)
        if any_prior and not same_ip:
            send_mail("Portfolio admin login from a new location",
                      f"User {username} signed in from an IP address not seen before: {ip}\n\n"
                      "If this was not you, change your password now.")
        h.send_json({"success": True, "token": token})
    else:
        record_failed_login(ip)
        with get_connection() as conn:
            failures = conn.execute("SELECT COUNT(*) AS n FROM login_attempts WHERE ip = ?", (ip,)).fetchone()["n"]
        log("", "Failed login", "user: " + username[:40], ip)
        if failures == MAX_LOGIN_ATTEMPTS:
            send_mail("Portfolio admin locked out an IP",
                      f"{MAX_LOGIN_ATTEMPTS} failed logins from {ip}. It is blocked for 15 minutes.")
        h.send_json({"error": "Invalid credentials"}, 401)
    return True


def change_password(h, data):
    user = h.get_admin()
    if not user:
        return unauthorized(h)
    current = str(data.get("current_password", ""))
    new = str(data.get("new_password", ""))
    if len(new) < 10:
        return bad(h, "New password must be at least 10 characters.")
    if new == current:
        return bad(h, "New password must be different.")
    ip = h.client_ip()
    if login_is_limited(ip):
        return bad(h, "Too many failed attempts. Try again in 15 minutes.", 429)
    if not authenticate_admin(user, current):
        record_failed_login(ip)
        return bad(h, "Current password is incorrect.", 403)
    clear_login_attempts(ip)

    token = h.headers.get("Authorization", "")[7:]
    with get_connection() as conn:
        conn.execute("UPDATE admins SET password_hash = ? WHERE username = ?", (hash_password(new), user))
        conn.execute("DELETE FROM sessions WHERE username = ? AND token_hash != ?", (user, _hash(token)))
    ip = h.client_ip()
    log(user, "Changed password", "other sessions signed out", ip)
    send_mail("Portfolio admin password changed", f"The password for {user} was changed from {ip}.")
    h.send_json({"success": True, "message": "Password changed. Other sessions were signed out."})
    return True


# ---------- RSS ----------

def base_url(h):
    env = os.environ.get("SITE_URL", "").rstrip("/")
    if env:
        return env
    host = (h.headers.get("x-forwarded-host") or h.headers.get("Host") or "localhost").split(",")[0].strip()
    proto = (h.headers.get("x-forwarded-proto") or "https").split(",")[0].strip()
    return f"{proto}://{host}"


def rfc822(value):
    try:
        if isinstance(value, str):
            value = datetime.fromisoformat(value)
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return format_datetime(value)
    except Exception:
        return format_datetime(datetime.now(timezone.utc))


def rss(h):
    base = base_url(h)
    with get_connection() as conn:
        posts = conn.execute("SELECT * FROM posts WHERE published = 1 ORDER BY id DESC LIMIT 30").fetchall()
    items = []
    for p in posts:
        link = f"{base}/blog/{p['id']}"
        old_link = f"{base}/post.html?id={p['id']}"
        text = IMAGE_LINE.sub("", p["content"]).strip()
        summary = text[:300] + ("..." if len(text) > 300 else "")
        items.append(
            f"<item><title>{escape(p['title'])}</title><link>{escape(link)}</link>"
            f"<guid>{escape(old_link)}</guid><pubDate>{rfc822(p['published_at'] or p['created_at'])}</pubDate>"
            f"<description>{escape(summary)}</description></item>")
    xml = ('<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>'
           "<title>Felix Otieno | Blog</title>"
           f"<link>{escape(base)}</link>"
           "<description>Cybersecurity and backend engineering articles by Felix Otieno.</description>"
           + "".join(items) + "</channel></rss>")
    send_raw(h, xml, "application/rss+xml; charset=utf-8",
             cache="public, s-maxage=300, stale-while-revalidate=600")
    return True


def robots(h):
    body = f"User-agent: *\nAllow: /\nSitemap: {base_url(h)}/sitemap.xml\n"
    send_raw(h, body, "text/plain; charset=utf-8", cache="public, s-maxage=3600")
    return True


def sitemap(h):
    base = escape(base_url(h))
    with get_connection() as conn:
        posts = conn.execute("SELECT id FROM posts WHERE published = 1 ORDER BY id DESC").fetchall()
    urls = [f"<url><loc>{base}/</loc></url>",
            f"<url><loc>{base}/case-studies/zero-trust.html</loc></url>"]
    urls += [f"<url><loc>{base}/blog/{p['id']}</loc></url>" for p in posts]
    xml = ('<?xml version="1.0" encoding="UTF-8"?>'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
           + "".join(urls) + "</urlset>")
    send_raw(h, xml, "application/xml; charset=utf-8", cache="public, s-maxage=600")
    return True


# ---------- routing hooks used by main.py ----------

def handle_get(h, path):
    if path.startswith("/api/private/"):
        return private.handle(h, "GET", path)
    photo = re.match(r"^/api/images/(\d{1,9})\.jpg$", path)
    if photo:
        return serve_image(h, int(photo.group(1)))
    if path == "/api/admin/images":
        if not h.get_admin():
            return unauthorized(h)
        with get_connection() as conn:
            rows = conn.execute("SELECT id FROM images ORDER BY id DESC").fetchall()
        h.send_json([{"id": r["id"], "url": f"{base_url(h)}/api/images/{r['id']}.jpg"} for r in rows])
        return True

    if path == "/api/projects":
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM projects WHERE published = 1 ORDER BY COALESCE(featured, 0) DESC, COALESCE(sort_order, 0), id ASC").fetchall()
        h.send_json([dict(r) for r in rows])
        return True

    if path == "/api/now":
        h.send_json(now_page())
        return True

    if path == "/api/admin/now":
        if not h.get_admin():
            return unauthorized(h)
        h.send_json(now_page())
        return True

    if path == "/api/profile":
        with get_connection() as conn:
            rows = conn.execute("SELECT * FROM profile_items ORDER BY sort_order, id").fetchall()
        items = [dict(r) for r in rows]
        h.send_json({"skills": [i for i in items if i["kind"] == "skill"],
                     "experience": [i for i in items if i["kind"] == "experience"]})
        return True

    article = re.match(r"^/blog/([0-9]{1,9})$", path)
    if article:
        return blog.page(h, int(article.group(1)), base_url(h))

    if path == "/rss.xml":
        return rss(h)
    if path == "/robots.txt":
        return robots(h)
    if path == "/sitemap.xml":
        return sitemap(h)

    admin_lists = {
        "/api/admin/messages": "SELECT * FROM messages ORDER BY id DESC LIMIT 200",
        "/api/admin/profile": "SELECT * FROM profile_items ORDER BY kind, sort_order, id",
        "/api/admin/activity": "SELECT * FROM activity_log ORDER BY id DESC LIMIT 100",
    }
    if path in admin_lists:
        if not h.get_admin():
            return unauthorized(h)
        with get_connection() as conn:
            rows = conn.execute(admin_lists[path]).fetchall()
        h.send_json([dict(r) for r in rows])
        return True

    return False


def handle_post(h, path, data):
    if path.startswith("/api/private/"):
        return private.handle(h, "POST", path, data=data)
    if path == "/api/contact":
        return contact(h, data)
    if path == "/api/admin/login":
        return login(h, data)
    if path == "/api/admin/password":
        return change_password(h, data)
    if path == "/api/admin/logout":
        user = h.get_admin()
        if user:
            log(user, "Logout", "", h.client_ip())
        return False        # main.py still deletes the session

    if path == "/api/admin/now":
        return save_now(h, data)

    audit(h, "POST", path)
    if path == "/api/admin/projects":
        return create_project(h, data)
    if path == "/api/admin/profile":
        return create_profile(h, data)
    if path == "/api/admin/images":
        return create_image(h, data)
    return False


def handle_put(h, path, rid, data):
    if path.startswith("/api/private/"):
        return private.handle(h, "PUT", path, rid, data)
    audit(h, "PUT", path)
    if path.startswith("/api/admin/projects/"):
        return update_project(h, rid, data)
    if path.startswith("/api/admin/profile/"):
        return update_profile(h, rid, data)
    if path.startswith("/api/admin/messages/"):
        with get_connection() as conn:
            cur = conn.execute("UPDATE messages SET is_read = ? WHERE id = ?",
                               (int(to_bool(data.get("is_read", True))), rid))
        if cur.rowcount == 0:
            return bad(h, "Message not found", 404)
        h.send_json({"success": True})
        return True
    return False


def handle_delete(h, path, rid):
    if path.startswith("/api/private/"):
        return private.handle(h, "DELETE", path, rid)
    audit(h, "DELETE", path)
    if path.startswith("/api/admin/activity/"):
        user = h.get_admin()
        with get_connection() as conn:
            if path.startswith("/api/admin/activity/row/"):
                cur = conn.execute("DELETE FROM activity_log WHERE id = ?", (rid,))
                note = f"entry {rid}"
            elif path.startswith("/api/admin/activity/older/"):
                if rid == 0:
                    cur = conn.execute("DELETE FROM activity_log")
                    note = "all entries"
                else:
                    cur = conn.execute("DELETE FROM activity_log WHERE created < ?",
                                       (time.time() - rid * 86400,))
                    note = f"entries older than {rid} days"
            else:
                return bad(h, "Not found", 404)
        log(user, "Cleared activity log", f"{note} ({cur.rowcount} removed)", h.client_ip())
        h.send_json({"success": True, "removed": cur.rowcount})
        return True
    for prefix, table, label in (("/api/admin/messages/", "messages", "Message"),
                                 ("/api/admin/profile/", "profile_items", "Item"),
                                 ("/api/admin/images/", "images", "Photo")):
        if path.startswith(prefix):
            with get_connection() as conn:
                cur = conn.execute(f"DELETE FROM {table} WHERE id = ?", (rid,))
            if cur.rowcount == 0:
                return bad(h, f"{label} not found", 404)
            h.send_json({"success": True, "message": f"{label} deleted"})
            return True
    return False


# ---------- Phase 1: editable homepage ----------
from app import site  # noqa: E402

_handle_get, _handle_post = handle_get, handle_post


def handle_get(h, path):
    return site.handle_get(h, path) or _handle_get(h, path)


def handle_post(h, path, data):
    return site.handle_post(h, path, data, log) or _handle_post(h, path, data)
