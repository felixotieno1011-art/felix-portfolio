import re
from app.database import get_connection, initialize_database

def norm(t): return re.sub(r"[^a-z0-9]", "", t.lower())

PROJECTS = [
 ("FelPesa — Digital Wallet",
  "Kenyan fintech sandbox featuring digital wallets, secure transfers, PayBill, Till payments, airtime, M-Pesa sandbox integration and a double-entry transaction ledger. Uses idempotency keys, row locking to prevent double-spends and M-Pesa Daraja callback verification. 110 passing tests. Sandbox project. No real customer funds are held.",
  "FastAPI, PostgreSQL, Redis, React, TypeScript, Docker", "https://github.com/felixotieno1011-art/Felpesa", 1),
 ("FelChat — AI Security Assistant",
  "AI-powered security assistant with live chat, CVE search using pgvector RAG over a database of 500+ CVEs, AI log analysis, JWT authentication and prompt injection defences.",
  "FastAPI, PostgreSQL, pgvector, Redis, Groq", "https://github.com/felixotieno1011-art/felchat", 1),
 ("Zero-Trust API Gateway",
  "Secure reverse proxy with JWT authentication, a custom web application firewall and Redis-backed rate limiting to protect backend microservices. 69 passing tests run in a GitHub Actions CI pipeline.",
  "Node.js, Redis, JWT, WAF, GitHub Actions", "https://github.com/felixotieno1011-art/zero-trust-gateway", 1),
 ("Cloud-Native SIEM",
  "Security monitoring platform with WebSocket streaming of system metrics and authentication logs, real-time detection rules and a React security-alert dashboard.",
  "Python, FastAPI, React, PostgreSQL, Redis", "https://github.com/felixotieno1011-art/cloud-native-siem", 0),
 ("DevSecOps Honeypot Factory",
  "Infrastructure-as-code workflow (Ansible, Docker, GitHub Actions) that deploys a Cowrie SSH honeypot and automates collection and analysis of its logs.",
  "Cowrie, Ansible, Docker, GitHub Actions", "https://github.com/felixotieno1011-art/honeypot-factory", 0),
 ("Recon Platform",
  "Automated vulnerability scanning platform with strict allowlist-based scope enforcement so scans stay within authorised targets. Built with Starlette, Redis and arq. 24 passing tests.",
  "Starlette, Redis, arq, SQLite, React", "https://github.com/felixotieno1011-art/recon-platform", 0),
]
SKILLS = [
 ("Backend", "Python · FastAPI · Node.js · PostgreSQL · Redis"),
 ("Security", "JWT · WAF · Rate Limiting · OWASP Top 10 · SIEM"),
 ("AI & Development", "React · JavaScript · RAG · pgvector"),
 ("DevOps", "Docker · Ansible · GitHub Actions · CI/CD · Linux · Git"),
]
EXPERIENCE = [
 ("Open-source contributor — datayoga-io/tracemodel", "Pull Request #49 · merged into main",
  "Authored the official CONTRIBUTING.md for this Python library, covering development setup, testing, documentation standards and licensing."),
 ("Security & backend engineering projects", "FelPesa · FelChat · Zero-Trust Gateway · SIEM · Honeypot Factory · Recon Platform",
  "Six projects spanning authentication, WAF and rate limiting, ledger integrity, CVE search with RAG, security monitoring and automated infrastructure. Automated test suites: 110 tests (FelPesa), 69 tests in GitHub Actions CI (Zero-Trust Gateway), 24 tests (Recon Platform)."),
]

POST_TITLE = "Preventing double-spends: idempotency keys and row locking in a wallet ledger"
POST_BODY = """When money moves through software, the dangerous bugs are rarely dramatic. They are quiet duplicates: a request retried after a timeout, two requests arriving at the same instant, a payment callback delivered twice. This post explains the three controls I used to defend against these cases in FelPesa, my digital wallet sandbox (no real customer funds are held), and why each one exists.

THE PROBLEM

Networks fail. A mobile client sends a transfer, the connection drops before the response arrives, and the user taps again. Payment providers also retry callbacks. If the server treats every request as brand new, one intended transfer becomes two.

CONTROL 1: IDEMPOTENCY KEYS

The client attaches a unique key to each money-moving request. The server stores the key together with the result of the first attempt. If the same key arrives again, the server returns the stored result instead of executing the transfer a second time. The user can retry safely, and so can any automated client.

CONTROL 2: ROW LOCKING

Idempotency keys stop repeated requests. They do not stop two different requests racing each other. Imagine a wallet holding 100 and two withdrawals of 80 arriving together. Both read the balance, both see enough money, both proceed. The fix is to lock the wallet row inside the transaction so the second request waits for the first to finish. Illustrative sketch (not copied from the project):

  BEGIN;
  SELECT balance FROM wallets WHERE id = :wallet_id FOR UPDATE;
  -- check balance, write ledger entries
  COMMIT;

CONTROL 3: A DOUBLE-ENTRY LEDGER

Every transfer is recorded as a debit and a matching credit, so the entries for each transaction sum to zero. Balances can be recomputed from the ledger, and any mismatch becomes visible instead of silently corrupting data.

VERIFYING PROVIDER CALLBACKS

Callbacks from a payment provider are inbound requests like any other, so they must be verified before they change any state. In FelPesa the M-Pesa Daraja callbacks are verified before a transaction is updated.

TESTING IT

These behaviours are only trustworthy if they are tested. The FelPesa suite currently has 110 passing tests, and the idempotency and concurrency cases are the ones I would not ship without.

The code is on GitHub: github.com/felixotieno1011-art/Felpesa
"""

initialize_database()
with get_connection() as conn:
    have = {norm(r["title"]): r["id"] for r in conn.execute("SELECT id, title FROM projects").fetchall()}
    for title, desc, tech, url, feat in PROJECTS:
        if norm(title) in have:
            conn.execute("UPDATE projects SET description = ?, technologies = ?, github_url = ? WHERE id = ?",
                         (desc, tech, url, have[norm(title)]))
            print("updated project:", title)
        else:
            conn.execute("INSERT INTO projects (title, description, technologies, github_url, image_url, published, featured) VALUES (?, ?, ?, ?, '', 1, ?)",
                         (title, desc, tech, url, feat))
            print("added project:", title)

    for kind, rows in (("skill", [(t, "", d) for t, d in SKILLS]), ("experience", EXPERIENCE)):
        for order, (title, sub, details) in enumerate(rows, start=1):
            row = conn.execute("SELECT id FROM profile_items WHERE kind = ? AND title = ?", (kind, title)).fetchone()
            if row:
                conn.execute("UPDATE profile_items SET subtitle = ?, details = ?, sort_order = ? WHERE id = ?", (sub, details, order, row["id"]))
            else:
                conn.execute("INSERT INTO profile_items (kind, title, subtitle, details, sort_order) VALUES (?, ?, ?, ?, ?)", (kind, title, sub, details, order))
            print(f"synced {kind}:", title)

    if conn.execute("SELECT id FROM posts WHERE title = ?", (POST_TITLE,)).fetchone():
        print("blog post already exists")
    else:
        conn.execute("INSERT INTO posts (title, content, published) VALUES (?, ?, 1)", (POST_TITLE, POST_BODY.strip()))
        print("published blog post")
print("Done.")
