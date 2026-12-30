import json
import os
import sys
import time
import urllib.request
import urllib.error

BASE = os.environ.get("API_BASE", "http://127.0.0.1:8000")
import getpass
USER = os.environ.get("ADMIN_USER") or input("Username: ").strip()
PASS = os.environ.get("ADMIN_PASS") or getpass.getpass("Password: ")

failures = []


def call(method, path, data=None, token=None):
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(BASE + path, data=body, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def check(name, cond, detail=""):
    print(("PASS  " if cond else "FAIL  ") + name + (f"  [{detail}]" if not cond else ""))
    if not cond:
        failures.append(name)


# --- authorization ---
s, _ = call("GET", "/api/admin/projects")
check("admin list blocked without token", s == 401, s)
s, _ = call("POST", "/api/admin/posts", {"title": "x", "content": "y"})
check("create blocked without token", s == 401, s)
s, _ = call("GET", "/api/admin/me", token="not-a-real-token")
check("bad token rejected", s == 401, s)

# --- login ---
creds = {"username": USER, "password": PASS}
SECRET = os.environ.get("TOTP_SECRET")
if SECRET:
    from app.totp import code_at
    # published RFC 6238 example, proves the code maths
    check("totp matches RFC example", code_at("GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", 1) == "287082")
    s, _ = call("POST", "/api/admin/login", creds)
    check("login without code rejected", s == 401, s)
    creds["code"] = code_at(SECRET, int(time.time() // 30))

s, r = call("POST", "/api/admin/login", creds)
check("login succeeds", s == 200 and r.get("token"), s)
if SECRET:
    s, _ = call("POST", "/api/admin/login", creds)
    check("same code cannot be used twice", s == 401, s)
token = r.get("token")
if not token:
    sys.exit("Cannot continue without a token")

s, r = call("GET", "/api/admin/me", token=token)
check("session valid", s == 200 and r.get("username") == USER, s)

# --- projects ---
s, r = call("POST", "/api/admin/projects",
            {"title": "ZZ test project", "description": "desc", "published": False},
            token)
check("project create", s == 201 and r.get("project_id"), s)
pid = r.get("project_id")

_, pub = call("GET", "/api/projects")
check("unpublished project hidden publicly",
      not any(p["id"] == pid for p in pub))

s, _ = call("PUT", f"/api/admin/projects/{pid}",
            {"title": "ZZ test project edited", "published": True}, token)
check("project edit + publish", s == 200, s)

_, pub = call("GET", "/api/projects")
match = [p for p in pub if p["id"] == pid]
check("published project visible publicly",
      match and match[0]["title"] == "ZZ test project edited")

s, _ = call("PUT", f"/api/admin/projects/{pid}", {"published": False}, token)
_, pub = call("GET", "/api/projects")
check("project unpublish hides it", not any(p["id"] == pid for p in pub))

s, _ = call("POST", "/api/admin/projects", {"title": "", "description": ""}, token)
check("project validation rejects empty", s == 400, s)

# --- posts ---
s, r = call("POST", "/api/admin/posts",
            {"title": "ZZ test post", "content": "body", "published": False},
            token)
check("post create", s == 201 and r.get("post_id"), s)
aid = r.get("post_id")

s, _ = call("GET", f"/api/posts/{aid}")
check("unpublished post 404 publicly", s == 404, s)

s, _ = call("PUT", f"/api/admin/posts/{aid}",
            {"content": "new body", "published": True}, token)
check("post edit + publish", s == 200, s)

s, r = call("GET", f"/api/posts/{aid}")
check("published post readable", s == 200 and r.get("content") == "new body", s)
first_published = r.get("published_at")
check("publish date set", bool(first_published), r)
check("not marked edited on first publish", r.get("updated_at") is None, r)

call("PUT", f"/api/admin/posts/{aid}", {"published": False}, token)
call("PUT", f"/api/admin/posts/{aid}", {"published": True}, token)
_, r = call("GET", f"/api/posts/{aid}")
check("republish keeps publish date", r.get("published_at") == first_published, r)
check("republish is not an edit", r.get("updated_at") is None, r)

call("PUT", f"/api/admin/posts/{aid}", {"content": "newer body"}, token)
_, r = call("GET", f"/api/posts/{aid}")
check("text change marks post edited", bool(r.get("updated_at")), r)

s, _ = call("GET", "/api/posts/abc")
check("bad post id rejected", s == 400, s)

# --- article page for link previews ---
def get_page(path):
    try:
        with urllib.request.urlopen(BASE + path) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()

call("PUT", f"/api/admin/posts/{aid}", {"title": 'ZZ <b>"post"</b>'}, token)
s, html = get_page(f"/blog/{aid}")
check("article page served", s == 200 and 'property="og:title"' in html, s)
check("article title is escaped", "<b>" not in html and "&lt;b&gt;" in html)
call("PUT", f"/api/admin/posts/{aid}", {"published": False}, token)
s, html = get_page(f"/blog/{aid}")
check("draft has no article page", s == 404 and "ZZ" not in html, s)

# --- cleanup / delete ---
s, _ = call("DELETE", f"/api/admin/posts/{aid}", token=token)
check("post delete", s == 200, s)
s, _ = call("DELETE", f"/api/admin/posts/{aid}", token=token)
check("post delete again -> 404", s == 404, s)
s, _ = call("DELETE", f"/api/admin/projects/{pid}", token=token)
check("project delete", s == 200, s)
s, _ = call("DELETE", f"/api/admin/projects/{pid}", token=token)
check("project delete again -> 404", s == 404, s)

# --- now page ---
s, _ = call("POST", "/api/admin/now", {"content": "x"})
check("now page blocked without token", s == 401, s)
_, before = call("GET", "/api/admin/now", token=token)
s, _ = call("POST", "/api/admin/now", {"content": "ZZ testing"}, token)
_, r = call("GET", "/api/now")
check("now page saved", s == 200 and r.get("content") == "ZZ testing" and r.get("updated_at"), r)
s, _ = call("POST", "/api/admin/now", {"content": "x" * 5001}, token)
check("now page length limit", s == 400, s)
call("POST", "/api/admin/now", {"content": before.get("content", "")}, token)

# --- private tasks ---
for method, url in (("GET", "/api/private/tasks"), ("POST", "/api/private/tasks"),
                    ("PUT", "/api/private/tasks/1"), ("DELETE", "/api/private/tasks/1")):
    s, _ = call(method, url, {"title": "x"} if method in ("POST", "PUT") else None)
    check(f"{method} tasks blocked without token", s == 401, s)
s, r = call("POST", "/api/private/tasks", {"title": "ZZ task", "due_date": "2027-01-15"}, token)
check("task create", s == 201 and r.get("id"), s)
tid = r.get("id")
s, _ = call("POST", "/api/private/tasks", {"title": ""}, token)
check("task needs a title", s == 400, s)
s, _ = call("POST", "/api/private/tasks", {"title": "x", "due_date": "2027-02-30"}, token)
check("task rejects impossible date", s == 400, s)
s, _ = call("PUT", f"/api/private/tasks/{tid}", {"done": True}, token)
_, rows = call("GET", "/api/private/tasks", token=token)
mine = [t for t in rows if t["id"] == tid]
check("task marked done, title kept", mine and mine[0]["done"] == 1 and mine[0]["title"] == "ZZ task", mine)
s, _ = call("DELETE", f"/api/private/tasks/{tid}", token=token)
check("task delete", s == 200, s)

# --- ideas and learning ---
for kind, later in (("ideas", "built"), ("learning", "done")):
    base = f"/api/private/{kind}"
    s, _ = call("GET", base)
    check(f"{kind} blocked without token", s == 401, s)
    s, r = call("POST", base, {"title": "ZZ item", "notes": "n"}, token)
    check(f"{kind} create", s == 201 and r.get("id"), s)
    iid = r.get("id")
    s, _ = call("PUT", f"{base}/{iid}", {"status": "nonsense"}, token)
    check(f"{kind} rejects unknown status", s == 400, s)
    call("PUT", f"{base}/{iid}", {"status": later}, token)
    _, rows = call("GET", base, token=token)
    mine = [x for x in rows if x["id"] == iid]
    check(f"{kind} update keeps notes", mine and mine[0]["status"] == later and mine[0]["notes"] == "n", mine)
    other = "learning" if kind == "ideas" else "ideas"
    s, _ = call("DELETE", f"/api/private/{other}/{iid}", token=token)
    check(f"{kind} not reachable through {other}", s == 404, s)
    s, _ = call("DELETE", f"{base}/{iid}", token=token)
    check(f"{kind} delete", s == 200, s)

# --- links ---
s, _ = call("GET", "/api/private/links")
check("links blocked without token", s == 401, s)
for bad_url in ("", "http://example.com/a", "javascript:alert(1)", "https://"):
    s, _ = call("POST", "/api/private/links", {"title": "x", "url": bad_url}, token)
    check(f"link rejects {bad_url!r}", s == 400, s)
s, r = call("POST", "/api/private/links",
            {"title": "ZZ link", "url": "https://drive.google.com/file/d/abc"}, token)
check("link create", s == 201 and r.get("id"), s)
lid = r.get("id")
call("PUT", f"/api/private/links/{lid}", {"title": "ZZ renamed"}, token)
_, rows = call("GET", "/api/private/links", token=token)
mine = [x for x in rows if x["id"] == lid]
check("link update keeps address", mine and mine[0]["url"] == "https://drive.google.com/file/d/abc", mine)
s, _ = call("DELETE", f"/api/private/links/{lid}", token=token)
check("link delete", s == 200, s)

# --- journal ---
s, _ = call("GET", "/api/private/journal")
check("journal blocked without token", s == 401, s)
if os.environ.get("JOURNAL_KEY"):
    s, r = call("POST", "/api/private/journal", {"entry_date": "2027-01-01", "body": "ZZ secret words"}, token)
    check("journal create", s == 201 and r.get("id"), s)
    jid = r.get("id")
    from app.database import get_connection
    with get_connection() as conn:
        stored = conn.execute("SELECT body FROM journal WHERE id = ?", (jid,)).fetchone()["body"]
    check("journal is encrypted in the database", "secret words" not in stored, stored)
    _, rows = call("GET", "/api/private/journal", token=token)
    check("journal reads back", any(x["id"] == jid and x["body"] == "ZZ secret words" for x in rows))
    s, _ = call("PUT", f"/api/private/journal/{jid}", {"entry_date": "2027-13-01", "body": "x"}, token)
    check("journal rejects bad date", s == 400, s)
    s, _ = call("DELETE", f"/api/private/journal/{jid}", token=token)
    check("journal delete", s == 200, s)

# --- logout ---
s, _ = call("POST", "/api/admin/logout", {}, token)
check("logout", s == 200, s)
s, _ = call("GET", "/api/admin/me", token=token)
check("token dead after logout", s == 401, s)

print()
if failures:
    print(f"{len(failures)} FAILED:", ", ".join(failures))
    sys.exit(1)
print("ALL BACKEND TESTS PASSED")
