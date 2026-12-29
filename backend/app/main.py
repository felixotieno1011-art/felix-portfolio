from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse
import json
import os
import time

from pathlib import Path
from urllib.parse import unquote
from app.database import initialize_database, get_connection
from app.admin import authenticate_admin
from app import extra
from app.security import (
    create_session, verify_session, delete_session,
    login_is_limited, record_failed_login, clear_login_attempts,
)
PROJECT_DIR = Path(__file__).resolve().parent.parent.parent
PUBLIC_DIR = PROJECT_DIR / "public"
PRIVATE_DIR = PROJECT_DIR / "private"
ENV_FILE = Path(__file__).resolve().parent.parent / ".env"

ADMIN_PATH = os.environ.get("ADMIN_PATH", "")
if ENV_FILE.exists():
    for line in ENV_FILE.read_text().splitlines():
        if line.startswith("ADMIN_PATH="):
            ADMIN_PATH = line.split("=", 1)[1].strip()
            break



class RequestTooLargeError(Exception):
    pass


class PortfolioHandler(BaseHTTPRequestHandler):

    PUBLIC_CACHE = ("/api/projects", "/api/posts", "/api/profile", "/api/now")

    def cache_policy(self, status):
        path = urlparse(self.path).path
        if status == 200 and self.command in ("GET", "HEAD") and (
            path in self.PUBLIC_CACHE or path.startswith("/api/posts/")
        ):
            return "public, s-maxage=60, stale-while-revalidate=300"
        return "no-store"

    def send_json(self, data, status=200):
        response = json.dumps(data, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", self.cache_policy(status))
        self.send_header("Content-Length", str(len(response)))
        self.end_headers()
        self.wfile.write(response)

    def read_data(self):
        raw_length = self.headers.get("Content-Length", "0")

        try:
            length = int(raw_length)
        except (TypeError, ValueError):
            raise ValueError("Invalid Content-Length")

        if length < 0:
            raise ValueError("Invalid request size")

        if length > 1024 * 1024:
            raise RequestTooLargeError("Request body too large")

        if length == 0:
            return {}

        try:
            data = json.loads(self.rfile.read(length))
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise ValueError("Invalid JSON")

        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object")

        return data

    def client_ip(self):
        if os.environ.get("VERCEL"):
            for header in ("x-vercel-forwarded-for", "x-real-ip"):
                value = self.headers.get(header, "").split(",")[0].strip()
                if value:
                    return value
        elif os.environ.get("TRUST_PROXY_HEADERS"):
            for header in ("CF-Connecting-IP", "True-Client-IP"):
                value = self.headers.get(header, "").strip()
                if value:
                    return value
        return self.client_address[0]

    def get_admin(self):
        auth = self.headers.get("Authorization", "")

        if not auth.startswith("Bearer "):
            return None

        return verify_session(auth[7:])


    def _safe(self, handler):
        try:
            handler()
        except Exception as exc:
            print("request failed:", repr(exc))
            try:
                self.send_json({"error": "Server error"}, 500)
            except Exception:
                pass

    def do_GET(self):
        self._safe(self._do_GET)

    def do_POST(self):
        self._safe(self._do_POST)

    def do_PUT(self):
        self._safe(self._do_PUT)

    def do_DELETE(self):
        self._safe(self._do_DELETE)

    def do_HEAD(self):
        import io
        real = self.wfile
        buf = io.BytesIO()
        self.wfile = buf
        try:
            self._safe(self._do_GET)
        finally:
            self.wfile = real
        real.write(buf.getvalue().split(b"\r\n\r\n", 1)[0] + b"\r\n\r\n")

    def _do_GET(self):

        path = urlparse(self.path).path

        if ADMIN_PATH and path in (ADMIN_PATH, ADMIN_PATH + "/private"):
            admin_file = PRIVATE_DIR / ("admin.html" if path == ADMIN_PATH else "dashboard.html")

            if admin_file.is_file():
                content = admin_file.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Robots-Tag", "noindex, nofollow")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
            else:
                self.send_json({"error": "Admin page not found"}, 404)
            return

        if path in ("/admin", "/admin.html"):
            return self.send_json({"error": "Not found"}, 404)


        if extra.handle_get(self, path):
            return

        if path == "/api/health":
            return self.send_json({"status": "ok"})

        if path == "/api/projects":
            with get_connection() as conn:
                rows = conn.execute(
                    "SELECT * FROM projects WHERE published = 1"
                ).fetchall()

            self.send_json([dict(row) for row in rows])

        elif path == "/api/posts":
            with get_connection() as conn:
                rows = conn.execute(
                    "SELECT * FROM posts WHERE published = 1 ORDER BY id DESC"
                ).fetchall()

            self.send_json([dict(row) for row in rows])

        elif path.startswith("/api/posts/"):
            post_id = path.rsplit("/", 1)[-1]

            if not post_id.isdigit():
                return self.send_json({"error": "Invalid article ID"}, 400)

            with get_connection() as conn:
                row = conn.execute(
                    "SELECT * FROM posts WHERE id = ? AND published = 1",
                    (int(post_id),)
                ).fetchone()

            if row:
                self.send_json(dict(row))
            else:
                self.send_json({"error": "Article not found"}, 404)

        elif path == "/api/admin/me":
            username = self.get_admin()

            if username:
                self.send_json({
                    "authenticated": True,
                    "username": username
                })
            else:
                self.send_json({"error": "Unauthorized"}, 401)

        elif path == "/api/admin/projects":
            if not self.get_admin():
                return self.send_json({"error": "Unauthorized"}, 401)

            with get_connection() as conn:
                rows = conn.execute(
                    "SELECT * FROM projects ORDER BY id DESC"
                ).fetchall()

            self.send_json([dict(row) for row in rows])

        elif path == "/api/admin/posts":
            if not self.get_admin():
                return self.send_json({"error": "Unauthorized"}, 401)

            with get_connection() as conn:
                rows = conn.execute(
                    "SELECT * FROM posts ORDER BY id DESC"
                ).fetchall()

            self.send_json([dict(row) for row in rows])

        elif path == "/" or not path.startswith("/api/"):
            relative_path = "index.html" if path == "/" else unquote(path.lstrip("/"))
            if "\x00" in relative_path:
                return self.send_json({"error": "Not found"}, 404)
            file_path = (PUBLIC_DIR / relative_path).resolve()

            if not file_path.is_relative_to(PUBLIC_DIR.resolve()) or not file_path.is_file():
                return self.send_json({"error": "Not found"}, 404)

            content_types = {
                ".html": "text/html; charset=utf-8",
                ".css": "text/css; charset=utf-8",
                ".js": "application/javascript; charset=utf-8",
                ".pdf": "application/pdf",
                ".png": "image/png",
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".svg": "image/svg+xml",
                ".webp": "image/webp",
                ".ico": "image/x-icon",
                ".json": "application/json",
                ".txt": "text/plain; charset=utf-8",
                ".woff2": "font/woff2",
                ".xml": "application/xml"
            }

            content = file_path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", content_types.get(file_path.suffix.lower(), "application/octet-stream"))
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        else:
            self.send_json({"error": "Not found"}, 404)

    def _do_POST(self):
        path = urlparse(self.path).path

        try:
            data = self.read_data()

            if extra.handle_post(self, path, data):
                return

            if path == "/api/admin/posts":
                if not self.get_admin():
                    return self.send_json(
                        {"error": "Unauthorized"}, 401
                    )

                title = str(data.get("title", "")).strip()
                content = str(data.get("content", "")).strip()

                if not title or not content:
                    return self.send_json({
                        "error": "Title and content are required"
                    }, 400)

                problem = extra.post_error(title, content)
                if problem:
                    return self.send_json({"error": problem}, 400)

                published = int(extra.to_bool(data.get("published", False)))

                with get_connection() as conn:
                    cursor = conn.execute("""
                        INSERT INTO posts (title, content, published, published_at)
                        VALUES (?, ?, ?, CASE WHEN ? = 1 THEN CURRENT_TIMESTAMP END)
                    """, (title, content, published, published))

                self.send_json({
                    "success": True,
                    "post_id": cursor.lastrowid,
                    "message": "Article created"
                }, 201)

            elif path == "/api/admin/logout":
                auth = self.headers.get("Authorization", "")

                if auth.startswith("Bearer "):
                    delete_session(auth[7:])

                self.send_json({"success": True})

            else:
                self.send_json({"error": "Not found"}, 404)

        except RequestTooLargeError:
            self.send_json({"error": "Request body too large"}, 413)

        except (ValueError, TypeError, json.JSONDecodeError):
            self.send_json({"error": "Invalid request data"}, 400)

    def _do_PUT(self):
        path = urlparse(self.path).path

        if not self.get_admin():
            return self.send_json({"error": "Unauthorized"}, 401)

        try:
            record_id = int(path.rsplit("/", 1)[-1])
            data = self.read_data()

            if extra.handle_put(self, path, record_id, data):
                return

            if path.startswith("/api/admin/posts/"):
                table = "posts"
                with get_connection() as conn:
                    existing = conn.execute(
                        "SELECT * FROM posts WHERE id = ?",
                        (record_id,)
                    ).fetchone()

                    if not existing:
                        return self.send_json(
                            {"error": "Article not found"}, 404
                        )

                    title = str(data.get("title", existing["title"])).strip()
                    content = str(data.get("content", existing["content"])).strip()

                    if not title or not content:
                        return self.send_json({
                            "error": "Title and content are required"
                        }, 400)

                    problem = extra.post_error(title, content)
                    if problem:
                        return self.send_json({"error": problem}, 400)

                    published = int(extra.to_bool(data.get("published", existing["published"])))
                    # "Edited" means the words changed after the post first went public.
                    edited = int(
                        existing["published_at"] is not None
                        and (title, content) != (existing["title"], existing["content"])
                    )

                    conn.execute("""
                        UPDATE posts
                        SET title = ?, content = ?, published = ?,
                            published_at = COALESCE(published_at, CASE WHEN ? = 1 THEN CURRENT_TIMESTAMP END),
                            updated_at = CASE WHEN ? = 1 THEN CURRENT_TIMESTAMP ELSE updated_at END
                        WHERE id = ?
                    """, (title, content, published, published, edited, record_id))

                return self.send_json({
                    "success": True,
                    "message": "Article updated"
                })

            return self.send_json({"error": "Not found"}, 404)

        except RequestTooLargeError:
            self.send_json({"error": "Request body too large"}, 413)

        except (ValueError, TypeError, json.JSONDecodeError):
            self.send_json({"error": "Invalid request"}, 400)

    def _do_DELETE(self):
        path = urlparse(self.path).path

        if not self.get_admin():
            return self.send_json({"error": "Unauthorized"}, 401)

        try:
            record_id = int(path.rsplit("/", 1)[-1])

            if extra.handle_delete(self, path, record_id):
                return

            if path.startswith("/api/admin/posts/"):
                table = "posts"
                label = "Article"
            elif path.startswith("/api/admin/projects/"):
                table = "projects"
                label = "Project"
            else:
                return self.send_json({"error": "Not found"}, 404)

            with get_connection() as conn:
                cursor = conn.execute(
                    f"DELETE FROM {table} WHERE id = ?",
                    (record_id,)
                )

                if cursor.rowcount == 0:
                    return self.send_json(
                        {"error": f"{label} not found"}, 404
                    )

            self.send_json({
                "success": True,
                "message": f"{label} deleted"
            })

        except ValueError:
            self.send_json({"error": "Invalid ID"}, 400)


def run_server():
    initialize_database()

    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8000"))

    server = HTTPServer((host, port), PortfolioHandler)

    print(f"Portfolio backend running at http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    run_server()
