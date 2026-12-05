import re

from app.database import get_connection, initialize_database

PROJECTS = [
    ("FelPesa — Digital Wallet",
     "Kenyan fintech sandbox featuring digital wallets, secure transfers, PayBill, Till payments, airtime, M-Pesa sandbox integration and a double-entry transaction ledger. Sandbox project. No real customer funds are held.",
     "FastAPI, PostgreSQL, Redis, React, TypeScript, Docker",
     "https://github.com/felixotieno1011-art/Felpesa", 1),
    ("FelChat — AI Security Assistant",
     "AI-powered security assistant with live chat, CVE search using pgvector RAG, log analysis and prompt injection defenses.",
     "FastAPI, PostgreSQL, Redis, Groq",
     "https://github.com/felixotieno1011-art/felchat", 1),
    ("Zero-Trust API Gateway",
     "Secure reverse proxy with JWT authentication, a custom web application firewall and Redis-based rate limiting.",
     "Node.js, Redis, JWT, WAF",
     "https://github.com/felixotieno1011-art/zero-trust-gateway", 1),
    ("Cloud-Native SIEM",
     "Real-time security monitoring with streamed metrics, authentication logs, detection rules and a React dashboard.",
     "Python, FastAPI, React, PostgreSQL",
     "https://github.com/felixotieno1011-art/cloud-native-siem", 0),
    ("DevSecOps Honeypot Factory",
     "Infrastructure-as-code pipeline that deploys Cowrie SSH honeypots and supports automated capture and analysis of login attempts.",
     "Cowrie, Ansible, Docker, CI/CD",
     "https://github.com/felixotieno1011-art/honeypot-factory", 0),
    ("Recon Platform",
     "Automated vulnerability scanning platform with strict allowlist-based scope enforcement to prevent unauthorized targets.",
     "Starlette, Redis, SQLite, React",
     "https://github.com/felixotieno1011-art/recon-platform", 0),
]

SKILLS = [
    ("Backend", "Python · FastAPI · Node.js · PostgreSQL · Redis"),
    ("Security", "JWT · WAF · Rate Limiting · SIEM · Incident Response"),
    ("AI & Development", "React · JavaScript · RAG · pgvector"),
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
