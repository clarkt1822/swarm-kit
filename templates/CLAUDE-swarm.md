
## Swarm

This project is built with the agent swarm (set up from the swarm kit; see SWARM.md there):

- **architect** (Opus) plans: docs/design/*.md and work orders in work-orders/. Run `/plan <feature>`.
- **Backend swarm** (code in <backend folders>) and **frontend swarm** (code in <frontend folders>): builder (Sonnet), tester, security, qa, docs (Haiku).
- **inspector** (Opus) reads the swarm logs (swarm-logs MCP), reviews the diff and writes lessons to docs/lessons.md.
- Run orders with `/run-wo WO-101` or every open one with `/swarm`. Review with `/inspect`.

Rules when running the swarm:
- The main session coordinates: it dispatches subagents and routes results; it does not edit application code (a hook enforces this for the folders in .swarm.json).
- Every subagent task description starts with the work order id and step, e.g. "WO-101 build".
- Every subagent reply ends with `WO:` and `STATUS:` lines; route on STATUS.
- Read docs/lessons.md before planning.

Security: top-tier security is the default. Follow docs/SECURITY_STANDARD.md. CRITICAL findings block a work order until fixed and re-audited. Never weaken the standard to get something working.
