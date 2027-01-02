"""Homepage built on the server from content edited in the admin."""
import json
import re
import time
from html import escape
from pathlib import Path

from app.database import get_connection

ORIGINAL = (Path(__file__).parent / "home_original.html").read_text(encoding="utf-8")
BUILT_IN = ("projects", "about", "journey", "experience", "blog", "education", "contact")
TYPES = BUILT_IN + ("text", "cards")


def section(kind, label, title, accent, intro="", body="", items=()):
    return {"id": kind, "type": kind, "label": label, "title": title, "accent": accent,
            "intro": intro, "body": body, "items": list(items), "hidden": False}


def original_paragraphs(start):
    block = ORIGINAL.split(start, 1)[1].split("</div>", 1)[0]
    return "\n\n".join(" ".join(p.split()) for p in re.findall(r"<p>(.*?)</p>", block, re.S))


def defaults():
    def card(title, subtitle, text):
        return {"title": title, "subtitle": subtitle, "text": text}
    return {
        "seo": {
            "title": "Felix Otieno | Security Engineer & Backend Developer",
            "description": "Felix Otieno — Backend Developer and Cybersecurity Engineer. Explore security engineering, backend systems and practical projects.",
            "share_description": "Backend developer and cybersecurity engineer in Nairobi. Secure systems, projects and technical writing.",
            "site_url": "https://felix-otieno.vercel.app",
            "share_image": "/og.png",
        },
        "settings": {"logo": "FO", "footer": "Felix Otieno. Built with purpose."},
        "hero": {
            "availability": "Open to Security & Backend Engineering Roles",
            "greeting": "HELLO, I'M", "first_name": "Felix", "last_name": "Otieno",
            "headline": "Building secure systems.\nBreaking them ethically.\nProving it in writing.",
            "description": "Backend developer focused on cybersecurity and secure infrastructure, based in Nairobi, Kenya. I build practical software, test how systems behave under pressure and document what I learn.",
            "keywords": "BACKEND DEVELOPMENT, CYBERSECURITY, SECURE INFRASTRUCTURE",
        },
        "buttons": [
            {"label": "Explore my work", "url": "#projects"},
            {"label": "Download CV ↓", "url": "/Felix_Otieno_Technology_CV.pdf"},
            {"label": "GitHub ↗", "url": "https://github.com/felixotieno1011-art"},
            {"label": "LinkedIn ↗", "url": "https://linkedin.com/in/felix-otieno-967b46392"},
        ],
        "nav": [{"label": a, "url": b} for a, b in (
            ("Projects", "#projects"), ("About", "#about"), ("Skills", "#skills"),
            ("Experience", "#experience"), ("Learning", "#education"), ("Blog", "#blog"),
            ("Now", "/now.html"), ("Contact", "#contact"))],
        "contacts": [
            {"label": "Email ↗", "url": "mailto:felixotieno1011@gmail.com"},
            {"label": "WhatsApp ↗", "url": "https://wa.me/254759171461"},
            {"label": "GitHub ↗", "url": "https://github.com/felixotieno1011-art"},
            {"label": "LinkedIn ↗", "url": "https://linkedin.com/in/felix-otieno-967b46392"},
        ],
        "sections": [
            section("projects", "SELECTED WORK", "Projects built to", "solve problems."),
            section("about", "ABOUT & TOOLKIT", "Engineering with", "security in mind.",
                    intro="I'm a backend developer focused on building secure APIs, reliable backend services and practical security tools. I enjoy investigating how systems fail, strengthening their defences and documenting the engineering process."),
            section("journey", "THE PERSON BEHIND THE CODE", "My journey into", "technology.",
                    body=original_paragraphs('<div class="story-content">')),
            section("experience", "ADDITIONAL EXPERIENCE", "Working beyond", "the screen."),
            section("blog", "KNOWLEDGE & INSIGHTS", "Ideas, research &", "technical writing.",
                    intro="Practical lessons, cybersecurity research, development journeys and technical insights."),
            section("education", "TECHNICAL DEVELOPMENT", "Learning through", "building.", items=[
                card("Fullstack & Cybersecurity Master Program", "Technical Training · Completed", "Completed all 182 topics covering networking and infrastructure, backend and full-stack development, DevOps automation and cybersecurity."),
                card("Cisco Networking Academy", "Cybersecurity Training", "Junior Cybersecurity Analyst Career Path and Introduction to Cybersecurity."),
                card("IBM SkillsBuild", "Artificial Intelligence", "Artificial Intelligence Fundamentals."),
                card("Independent Engineering Practice", "Continuous hands-on development", "Building and improving backend services, APIs, databases, security tooling and infrastructure through practical projects."),
            ]),
            section("contact", "CONTACT", "Let's build something", "secure.",
                    intro="Have an opportunity, a project or a technical conversation in mind? Reach out."),
        ],
    }


# ---------- storage and validation ----------

def load():
    with get_connection() as conn:
        row = conn.execute("SELECT content FROM pages WHERE slug = 'site'").fetchone()
    return json.loads(row["content"]) if row else defaults()


def text(value, limit=5000):
    return str(value or "").replace("\r\n", "\n").strip()[:limit]


def link(value):
    value = text(value, 500)
    if value and not re.match(r"^(https?://|mailto:|tel:|#|/(?!/))", value, re.I):
        raise ValueError(f"Link not allowed: {value[:60]}")
    return value


def rows(value, keys, limit=30):
    if not isinstance(value, list) or len(value) > limit:
        raise ValueError("A list is missing or too long")
    return [{k: link(r.get(k)) if k == "url" else text(r.get(k)) for k in keys} for r in value]


def clean(data):
    base = defaults()
    out = {}
    for group in ("seo", "settings", "hero"):
        out[group] = {k: text(data[group].get(k)) for k in base[group]}
    for key in ("site_url", "share_image"):
        out["seo"][key] = link(out["seo"][key])
    for key in ("buttons", "nav", "contacts"):
        out[key] = rows(data[key], ("label", "url"))
    sections, seen = [], set()
    for s in data["sections"][:30]:
        kind, sid = text(s.get("type"), 20), text(s.get("id"), 40)
        if kind in BUILT_IN:
            sid = kind
        if kind not in TYPES or not re.fullmatch(r"[a-z0-9-]+", sid) or sid in seen:
            raise ValueError("Invalid or duplicate section")
        seen.add(sid)
        item = {k: text(s.get(k)) for k in ("label", "title", "accent", "intro", "body")}
        item.update(id=sid, type=kind, hidden=bool(s.get("hidden")),
                    items=rows(s.get("items", []), ("title", "subtitle", "text")))
        sections.append(item)
    out["sections"] = sections
    return out


# ---------- rendering ----------

def e(value):
    return escape(str(value))


def anchor(item, cls=""):
    url = item["url"]
    extra = ' target="_blank" rel="noopener noreferrer"' if url.startswith("http") else ""
    if url.lower().endswith(".pdf"):
        extra += " download"
    return f'<a href="{e(url)}"{f" class={chr(34)}{cls}{chr(34)}" if cls else ""}{extra}>{e(item["label"])}</a>'


def nav_link(item):
    special = {"#blog": "blogNav", "/now.html": "nowNav"}.get(item["url"])
    html = anchor(item)
    return html.replace("<a ", f'<a id="{special}" hidden ', 1) if special else html


def original_block(pattern):
    found = re.search(pattern, ORIGINAL, re.S)
    return found.group(1) if found else ""


def profile_html(kind):
    with get_connection() as conn:
        found = conn.execute("SELECT * FROM profile_items WHERE kind = ? ORDER BY sort_order, id", (kind,)).fetchall()
    return [{"title": r["title"], "subtitle": r["subtitle"], "text": r["details"]} for r in found]


def cards(items, cls="experience-item"):
    out = []
    for i in items:
        sub = f'<p class="experience-sub">{e(i["subtitle"])}</p>' if i["subtitle"] else ""
        body = f'<p>{e(i["text"])}</p>' if i["text"] else ""
        out.append(f'<article class="{cls}"><h3>{e(i["title"])}</h3>{sub}{body}</article>')
    return "".join(out)


def render_section(s, data):
    kind = s["type"]
    head = (f'<p class="section-label">{e(s["label"])}</p>'
            f'<h2 class="section-title">{e(s["title"])} <span>{e(s["accent"])}</span></h2>')
    if s["intro"]:
        head += f'<p class="section-description">{e(s["intro"])}</p>'
    paragraphs = "".join(f"<p>{e(p)}</p>" for p in s["body"].split("\n\n") if p.strip())
    body = f'<div class="story-content">{paragraphs}</div>' if paragraphs else ""
    if s["items"]:
        body += f'<div class="experience-list">{cards(s["items"])}</div>'

    if kind == "projects":
        grid = original_block(r'id="projectsGrid">(.*)</div>\s*</section>\s*<section class="section container" id="about"')
        body += f'<div class="projects-grid" id="projectsGrid">{grid}</div>'
    elif kind == "about":
        found = profile_html("skill")
        grid = cards(found, "skill-card") if found else original_block(r'id="skillsGrid">(.*?)</div>')
        body += f'<div class="toolkit" id="skills"><h3 class="toolkit-title">Technical toolkit</h3><div class="skills-grid" id="skillsGrid">{grid}</div></div>'
    elif kind == "experience":
        found = profile_html("experience")
        entries = cards(found) if found else original_block(r'id="experienceList">(.*?)</article>\s*</div>') + "</article>"
        body += f'<div class="experience-list" id="experienceList">{entries}</div>'
    elif kind == "blog":
        body += '<input type="search" id="blogSearch" class="search-input" placeholder="Search articles..." aria-label="Search articles"><div class="projects-grid" id="blogPosts"></div>'
    elif kind == "contact":
        links = "".join(anchor(c) for c in data["contacts"])
        form = original_block(r'(<form class="contact-form".*?</form>)')
        return (f'<section class="section contact-section" id="contact"><div class="container">{head}{body}'
                f'<div class="contact-links">{links}</div>{form}</div></section>')
    hidden = " hidden" if kind == "blog" else ""
    return f'<section class="section container" id="{e(s["id"])}"{hidden}>{head}{body}</section>'


def render(data):
    seo, hero, settings = data["seo"], data["hero"], data["settings"]
    base = seo["site_url"].rstrip("/")
    image = seo["share_image"]
    if image.startswith("/"):
        image = base + image
    lines = [e(x) for x in hero["headline"].split("\n") if x.strip()]
    if lines:
        lines[-1] = f"<span>{lines[-1]}</span>"
    buttons = "".join(anchor(b, "btn " + ("btn-primary" if i == 0 else "btn-outline"))
                      for i, b in enumerate(data["buttons"]))
    keywords = "".join(f"<span>{e(k.strip())}</span>" for k in hero["keywords"].split(",") if k.strip())
    sections = "".join(render_section(s, data) for s in data["sections"] if not s["hidden"])
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="theme-color" content="#f7f5ee">
<title>{e(seo["title"])}</title>
<meta name="description" content="{e(seo["description"])}">
<meta property="og:type" content="website">
<meta property="og:title" content="{e(seo["title"])}">
<meta property="og:description" content="{e(seo["share_description"])}">
<meta property="og:url" content="{e(base)}/">
<meta property="og:image" content="{e(image)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{e(image)}">
<link rel="canonical" href="{e(base)}/">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/css/style.css">
<link rel="alternate" type="application/rss+xml" title="Blog" href="/rss.xml">
</head>
<body>
<header class="header"><nav class="nav container">
<a href="#" class="logo">{e(settings["logo"])}<span>.</span></a>
<button class="menu-toggle" id="menuToggle" aria-label="Toggle navigation" aria-expanded="false">☰</button>
<div class="nav-links" id="navLinks">{"".join(nav_link(n) for n in data["nav"])}</div>
</nav></header>
<main>
<section class="hero container">
<div class="availability"{"" if hero["availability"] else " hidden"}><span class="status-dot"></span>{e(hero["availability"])}</div>
<p class="eyebrow">{e(hero["greeting"])}</p>
<h1>{e(hero["first_name"])} <span>{e(hero["last_name"])}</span></h1>
<h2>{"<br>".join(lines)}</h2>
<p class="hero-description">{e(hero["description"])}</p>
<div class="hero-actions">{buttons}</div>
<div class="hero-meta">{keywords}</div>
</section>
{sections}
</main>
<footer class="footer"><div class="container">
<p>© <span id="year">2027</span> {e(settings["footer"])}</p><a href="#">Back to top ↑</a>
</div></footer>
<script src="/js/main.js"></script>
</body>
</html>"""


# ---------- routes ----------

KEEP_VERSIONS = 20


def send_html(h, html, cache):
    body = html.encode("utf-8")
    h.send_response(200)
    h.send_header("Content-Type", "text/html; charset=utf-8")
    h.send_header("Content-Length", str(len(body)))
    h.send_header("Cache-Control", cache)
    h.end_headers()
    h.wfile.write(body)


def read(conn, slug):
    row = conn.execute("SELECT content FROM pages WHERE slug = ?", (slug,)).fetchone()
    return json.loads(row["content"]) if row else None


def write(conn, slug, data):
    content = json.dumps(data, ensure_ascii=False)
    if read(conn, slug) is None:
        conn.execute("INSERT INTO pages (slug, content) VALUES (?, ?)", (slug, content))
    else:
        conn.execute("UPDATE pages SET content = ?, updated_at = CURRENT_TIMESTAMP WHERE slug = ?", (content, slug))


def versions(conn):
    found = conn.execute("SELECT slug FROM pages WHERE slug LIKE ? ORDER BY slug DESC", ("site_v_%",)).fetchall()
    return [r["slug"] for r in found]


def state():
    with get_connection() as conn:
        draft = read(conn, "site_draft")
        live = read(conn, "site") or defaults()
        history = [{"id": slug, "time": int(slug[7:])} for slug in versions(conn)]
    return {"content": draft or live, "has_draft": draft is not None, "versions": history}


def publish(data):
    with get_connection() as conn:
        live = read(conn, "site") or defaults()
        if live != data:
            write(conn, f"site_v_{int(time.time() * 1000)}", live)
            for slug in versions(conn)[KEEP_VERSIONS:]:
                conn.execute("DELETE FROM pages WHERE slug = ?", (slug,))
            write(conn, "site", data)
        conn.execute("DELETE FROM pages WHERE slug = ?", ("site_draft",))


def handle_get(h, path):
    from app.main import ADMIN_PATH
    if path in ("/", "/index.html"):
        send_html(h, render(load()), "public, s-maxage=60, stale-while-revalidate=300")
    elif ADMIN_PATH and path == ADMIN_PATH + "/content":
        page = Path(__file__).resolve().parents[2] / "private" / "content.html"
        send_html(h, page.read_text(encoding="utf-8"), "no-store")
    elif path == "/api/admin/site":
        if h.get_admin():
            h.send_json(state())
        else:
            h.send_json({"error": "Unauthorized"}, 401)
    else:
        return False
    return True


def handle_post(h, path, data, log):
    actions = {"/api/admin/site" + x: x.strip("/") or "draft"
               for x in ("", "/preview", "/publish", "/discard", "/restore")}
    action = actions.get(path)
    if not action:
        return False
    user = h.get_admin()
    if not user:
        h.send_json({"error": "Unauthorized"}, 401)
        return True
    result = {"success": True}
    try:
        if action == "preview":
            result["html"] = render(clean(data))
        elif action == "draft":
            cleaned = clean(data)
            with get_connection() as conn:
                write(conn, "site_draft", cleaned)
        elif action == "publish":
            publish(clean(data))
        elif action == "discard":
            with get_connection() as conn:
                conn.execute("DELETE FROM pages WHERE slug = ?", ("site_draft",))
        else:  # restore an old version into the draft, so it can be checked first
            slug = str(data.get("id", ""))
            with get_connection() as conn:
                old = read(conn, slug) if re.fullmatch(r"site_v_\d+", slug) else None
                if old is None:
                    raise ValueError("Version not found")
                write(conn, "site_draft", old)
    except (KeyError, AttributeError, TypeError, ValueError) as exc:
        h.send_json({"error": str(exc) or "Invalid content"}, 400)
        return True
    if action != "preview":
        log(user, f"Site content: {action}", "", h.client_ip())
    h.send_json(result)
    return True
