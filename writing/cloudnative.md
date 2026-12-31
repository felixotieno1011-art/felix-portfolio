Cloud-Native SIEM

A small security monitoring system that collects data from a machine and raises alerts. It is a learning project.

## The problem
Signs of an attack can be spread across logs, open ports and system activity. They are easy to miss when nobody is watching them together.

## What it does
- An agent collects system metrics, open ports and authentication logs
- The data is streamed to a backend over WebSockets
- Five detection rules check it in real time
- A React dashboard shows the alerts

## Why stream the data
A WebSocket keeps one connection open, so the agent can send new data as it appears instead of waiting to be asked.

## Detection by rules
Rules are easy to read, test and explain. The trade-off is that they only catch the patterns they were written for.

## Testing
The project has 33 tests that run in CI. It is built with Python, Starlette, React, PostgreSQL and Redis.

## Limits
Five rules cover only a small part of possible attacks. This project is not a replacement for a production monitoring system.
