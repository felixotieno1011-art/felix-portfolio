"""Blog article pages built on the server, so link previews can read them."""
import re
from datetime import date
from html import escape

from app.database import get_connection

IMAGE = re.compile(r"^\s*(https://\S+\.(?:png|jpe?g|webp|gif|svg))\s*(?:\|\s*(.*?))?\s*$", re.I)

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="theme-color" content="#f7f5ee">
  <title>{title} | Felix Otieno</title>
{meta}
  <link rel="icon" href="/favicon.svg" type="image/svg+xml">
  <link rel="stylesheet" href="/css/style.css">
  <style>
    .article-container {{ max-width: 850px; margin: 80px auto; padding: 0 20px; }}
    .article-content {{ white-space: pre-wrap; overflow-wrap: anywhere; color: var(--muted); line-height: 1.9; margin-top: 35px; }}
    .article-content figure {{ margin: 24px 0; white-space: normal; }}
    .article-content img {{ max-width: 100%; height: auto; border-radius: 8px; display: block; margin: auto; }}
    .article-content figcaption {{ font-size: 0.85rem; text-align: center; margin-top: 8px; }}
    .article-meta {{ color: var(--accent); font-family: monospace; margin-top: 15px; }}
    .back-link {{ display: inline-block; color: var(--accent); font-weight: 700; margin-bottom: 35px; }}
  </style>
</head>
<body>
  <main class="article-container">
    <a class="back-link" href="/#blog">← Back to Blog</a>
    <article>
      <p class="section-label">KNOWLEDGE &amp; INSIGHTS</p>
      <h1 class="section-title">{title}</h1>
      <p class="article-meta">{dates}</p>
      <div class="article-content">{body}</div>
    </article>
  </main>
</body>
</html>
"""


def nice_date(value):
    day = date.fromisoformat(str(value)[:10])
    return f"{day.day} {day:%B %Y}"


def render_body(content):
    parts, text, first_image = [], [], ""

    def flush():
        if text:
            parts.append(escape("\n".join(text)))
            text.clear()

    for line in content.splitlines():
        match = IMAGE.match(line)
        if not match:
            text.append(line)
            continue
        flush()
        url, caption = match.group(1), match.group(2) or ""
        first_image = first_image or url
        figure = f'<figure><img src="{escape(url)}" alt="{escape(caption or "Article illustration")}">'
        if caption:
            figure += f"<figcaption>{escape(caption)}</figcaption>"
        parts.append(figure + "</figure>")
    flush()
    return "".join(parts), first_image


def summary(content):
    words = " ".join(line for line in content.splitlines() if not IMAGE.match(line)).split()
    text = " ".join(words)
    return text[:197] + "..." if len(text) > 200 else text


def respond(h, html, status, cache):
    data = html.encode("utf-8")
    h.send_response(status)
    h.send_header("Content-Type", "text/html; charset=utf-8")
    h.send_header("Content-Length", str(len(data)))
    h.send_header("Cache-Control", cache)
    h.end_headers()
    h.wfile.write(data)


def page(h, post_id, base):
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM posts WHERE id = ? AND published = 1", (post_id,)).fetchone()
    if not row:
        respond(h, PAGE.format(title="Article unavailable", meta='  <meta name="robots" content="noindex">',
                               dates="", body="This article was not found or is no longer published."),
                404, "no-store")
        return True

    body, image = render_body(row["content"])
    url = f"{base}/blog/{post_id}"
    tags = [("name", "description", summary(row["content"])),
            ("property", "og:type", "article"),
            ("property", "og:site_name", "Felix Otieno"),
            ("property", "og:title", row["title"]),
            ("property", "og:description", summary(row["content"])),
            ("property", "og:url", url),
            ("property", "og:image", image or f"{base}/og.png"),
            ("name", "twitter:card", "summary_large_image")]
    meta = "\n".join(f'  <meta {kind}="{key}" content="{escape(value)}">' for kind, key, value in tags)
    meta += f'\n  <link rel="canonical" href="{escape(url)}">'

    dates = "Published " + nice_date(row["published_at"] or row["created_at"])
    if row["updated_at"]:
        dates += " · Edited " + nice_date(row["updated_at"])

    respond(h, PAGE.format(title=escape(row["title"]), meta=meta, dates=dates, body=body),
            200, "public, s-maxage=60, stale-while-revalidate=300")
    return True
