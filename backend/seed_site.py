import re

from app.database import get_connection, initialize_database

PROJECTS = [
 ('FelPesa — Digital Wallet',
  'Kenyan fintech sandbox with wallets, transfers, PayBill, Till, airtime and M-Pesa sandbox payments on a double-entry ledger. Idempotency keys and row locking prevent double-spends; top-ups are credited only after a callback and a confirming status query. 110 passing tests. Sandbox project. No real customer funds are held.',
  'FastAPI, PostgreSQL, Redis, React, TypeScript, Docker', "https://github.com/felixotieno1011-art/Felpesa", 1),
 ('Zero-Trust API Gateway',
  "Reverse proxy that puts JWT authentication, a custom web application firewall, Redis sliding-window rate limiting and audit logging in front of backend services. Reusing a rotated refresh token revokes all of that user's sessions. 69 passing tests in GitHub Actions CI.",
  'Python, Starlette, Redis, PostgreSQL, JWT, WAF', "https://github.com/felixotieno1011-art/zero-trust-gateway", 1),
 ('FelChat — AI Security Assistant',
  'AI security assistant with live chat, CVE search using pgvector RAG over 500 NIST CVEs, log analysis for brute-force and path-traversal attempts, JWT authentication and prompt-injection defenses.',
  'FastAPI, PostgreSQL, pgvector, Redis, Groq', "https://github.com/felixotieno1011-art/felchat", 1),
 ('Cloud-Native SIEM',
  'An agent streams system metrics, open ports and auth logs over WebSockets to a backend with five real-time detection rules and a React alert dashboard. 33 tests run in CI.',
  'Python, Starlette, React, PostgreSQL, Redis', "https://github.com/felixotieno1011-art/cloud-native-siem", 0),
 ('DevSecOps Honeypot Factory',
  'Pipeline demonstration that builds a Cowrie SSH honeypot with GitHub Actions, deploys it with Ansible and analyzes its JSON logs. The analysis is exercised on synthetic demo data.',
  'Cowrie, Ansible, Docker, GitHub Actions', "https://github.com/felixotieno1011-art/honeypot-factory", 0),
 ('Recon Platform',
  'Automated vulnerability scanning platform with strict allowlist-based scope enforcement so scans stay within authorized targets. 24 passing tests.',
  'Starlette, Redis, arq, SQLite, React', "https://github.com/felixotieno1011-art/recon-platform", 0),
]

SKILLS = [
    ("Backend", "Python · FastAPI · Starlette · Node.js · PostgreSQL · Redis"),
    ("Security", "JWT · WAF · Rate Limiting · SIEM · Incident Response"),
    ("AI & Development", "React · TypeScript · JavaScript · RAG · pgvector"),
    ("DevOps", "Docker · Ansible · GitHub Actions · Git"),
]


def norm(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


initialize_database()

with get_connection() as conn:
    existing = {norm(r["title"]): r["id"] for r in conn.execute("SELECT id, title FROM projects").fetchall()}

    for title, description, tech, url, featured in PROJECTS:
        key = norm(title)
        if key in existing:
            if featured:
                conn.execute("UPDATE projects SET featured = 1 WHERE id = ?", (existing[key],))
            print("kept existing project:", title)
            continue
        conn.execute(
            "INSERT INTO projects (title, description, technologies, github_url, image_url, published, featured) "
            "VALUES (?, ?, ?, ?, '', 1, ?)", (title, description, tech, url, featured))
        print("added project:", title)

    have_skills = conn.execute("SELECT COUNT(*) AS n FROM profile_items WHERE kind = 'skill'").fetchone()["n"]
    if have_skills:
        print("skills already exist, left alone")
    else:
        for order, (title, details) in enumerate(SKILLS, start=1):
            conn.execute(
                "INSERT INTO profile_items (kind, title, subtitle, details, sort_order) VALUES ('skill', ?, '', ?, ?)",
                (title, details, order))
        print("added", len(SKILLS), "skill groups")

print("Done.")
