# Swarm project

This repo is built by an AI dev team running as Claude Code subagents:

- **architect** (Opus) plans: writes docs/design/*.md and work orders in work-orders/. Run with `/plan <feature>`.
- **Backend swarm** and **frontend swarm**: builder (Sonnet), tester, security, qa, docs (Haiku). Backend code lives in backend/, frontend code in frontend/.
- **inspector** (Opus) reads the swarm logs through the swarm-logs MCP server, reviews the diff, and writes lessons to docs/lessons.md.

Run orders with `/run-wo WO-101` or everything open with `/swarm`. Review with `/inspect`.

## Security
Top-tier security is the default on every project: follow docs/SECURITY_STANDARD.md. CRITICAL security findings block a work order until fixed and re-audited. Never weaken the standard to get something working.

## Rules for the main session
- Act as coordinator: dispatch subagents, don't write application code directly.
- Every subagent task description starts with the work order id and step, e.g. "WO-101 build". Hooks log these to logs/swarm.jsonl and the dashboard reads them.
- Every subagent reply ends with `WO:` and `STATUS:` lines. Route on STATUS.
- Read docs/lessons.md at the start of a session.
