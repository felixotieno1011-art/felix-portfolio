Recon Platform

An automated vulnerability scanning platform with strict limits on what it may scan. It is a learning project.

## The problem
A scanner pointed at the wrong target can cause harm and may be illegal. Scope has to be enforced by the system, not left to memory.

## What it does
- Runs automated vulnerability scans
- Checks targets against an allowlist
- Handles scanning work through a job queue

## Scope comes first
Only targets on the allowlist are within scope. Anything else should be refused before a scan starts.

## Why use a queue
Scans can take time. Queuing them with arq and Redis lets the web application stay responsive while the work runs separately.

## Testing
The project has 24 passing tests. It is built with Starlette, Redis, arq, SQLite and React.

## Limits
Automated scans can miss problems and report false alarms. Findings need manual checking, and scanning requires permission from the owner of the target.
