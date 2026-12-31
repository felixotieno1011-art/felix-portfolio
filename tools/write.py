"""python3 tools/write.py case felpesa   |   python3 tools/write.py blog FILE"""
import getpass, json, re, sys, urllib.request as u
from html import escape
from pathlib import Path

BASE = "https://felix-otieno.vercel.app"

def read(path):
    lines = Path(path).expanduser().read_text(encoding="utf-8").strip().splitlines()
    if any("TODO" in line for line in lines):
        sys.exit("Finish the TODO lines first.")
    if len(lines) < 2:
        sys.exit("First line is the title, then the text.")
    return lines[0].lstrip("# ").strip(), "\n".join(lines[1:]).strip()

def case(slug):
    if not re.fullmatch(r"[a-z0-9]+", slug):
        sys.exit("Use lowercase letters and numbers, e.g. felpesa")
    title, body = read(f"writing/{slug}.md")
    parts = []
    for block in re.split(r"\n\s*\n", body):
        lines = block.strip().splitlines()
        if lines and lines[0].startswith("## "):
            parts.append(f"<h2>{escape(lines.pop(0)[3:])}</h2>")
        if lines and all(l.startswith("- ") for l in lines):
            parts.append("<ul>" + "".join(f"<li>{escape(l[2:])}</li>" for l in lines) + "</ul>")
        elif lines:
            parts.append(f"<p>{escape(' '.join(lines))}</p>")
    old = Path("public/case-studies/zero-trust.html").read_text(encoding="utf-8")
    style = re.search(r"<style>.*?</style>", old, re.S).group(0)
    Path(f"public/case-studies/{slug}.html").write_text(f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{escape(title)} case study | Felix Otieno</title>
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/css/style.css">
{style}
</head>
<body>
<main class="study">
<a class="back-link" href="/#projects">← Back to projects</a>
<p class="section-label">CASE STUDY</p>
<h1 class="section-title">{escape(title)}</h1>
{chr(10).join(parts)}
</main>
</body>
</html>
""", encoding="utf-8")
    js = Path("public/js/main.js")
    text = js.read_text(encoding="utf-8")
    if not re.search(rf"^  {slug}: ", text, re.M):
        js.write_text(text.replace("const CASE_STUDIES = {\n", f'const CASE_STUDIES = {{\n  {slug}: "{slug}",\n'), encoding="utf-8")
    print(f"Built public/case-studies/{slug}.html. Now commit and push.")

def call(path, data, token=None):
    req = u.Request(BASE + path, json.dumps(data).encode(), {"Content-Type": "application/json"})
    if token:
        req.add_header("Authorization", "Bearer " + token)
    return json.load(u.urlopen(req))

def blog(path):
    title, content = read(path)
    token = call("/api/admin/login", {"username": input("Username: "),
                 "password": getpass.getpass("Password: "), "code": input("2FA code: ")})["token"]
    call("/api/admin/posts", {"title": title, "content": content, "published": False}, token)
    call("/api/admin/logout", {}, token)
    print("Saved as a draft. Read it in your admin, then publish.")

if len(sys.argv) != 3 or sys.argv[1] not in ("case", "blog"):
    sys.exit(__doc__)
(case if sys.argv[1] == "case" else blog)(sys.argv[2])
