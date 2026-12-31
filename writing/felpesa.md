FelPesa digital wallet

A Kenyan fintech sandbox for wallets and payments. It is a learning project and holds no real customer funds.

## The problem
Payment systems must stay correct when things go wrong. A user may tap twice, a network may drop, or two requests may try to spend the same balance at once.

## What it does
- Wallets and transfers
- PayBill, Till and airtime payments
- M-Pesa sandbox payments

## How money is recorded
FelPesa uses a double-entry ledger. Each movement of money is recorded on both sides, so balances can be traced and checked.

## Preventing double-spends
Idempotency keys let the system recognise a repeated request. Row locking makes competing updates to the same balance wait their turn.

## Confirming top-ups
A top-up is credited only after a callback and a confirming status query. A single incoming message is not enough.

## Testing
The project has 110 passing tests. It is built with FastAPI, PostgreSQL, Redis, React, TypeScript and Docker.

## Limits
This is a sandbox. Using it with real money would need further security review, operational safeguards and regulatory approval.
