FelChat AI security assistant

An assistant that helps with security questions, vulnerability lookup and log review. It is a learning project.

## The problem
Vulnerability details and server logs take time to search by hand. A general chat model may also answer from memory instead of from real records.

## What it does
- Live chat about security topics
- CVE search over 500 NIST vulnerability records
- Log analysis for brute-force and path-traversal attempts

## Grounding answers in records
CVE search uses retrieval augmented generation with pgvector. The system finds records related to the question and gives them to the language model as context.

## Protecting the assistant
Users sign in with JWT authentication. A prompt-injection filter and rate limiting sit in front of the model, which is served through Groq.

## Built with
FastAPI, PostgreSQL, pgvector, Redis and Groq.

## Limits
The CVE collection covers 500 records, not every known vulnerability. Prompt-injection defences reduce risk but cannot stop every attempt. Important answers should be checked against the original advisory.
