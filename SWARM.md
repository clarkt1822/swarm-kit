# The Swarm method: setup instructions for Claude

You are reading this because the user said a project is using **the swarm**. This folder (the "swarm kit") is the source of the method. Set up the user's current project as below, then run the work the swarm way.

Call this folder `KIT` (the folder this file is in). Call the user's project `PROJECT` (the folder Claude Code is working in). Never change anything in KIT. In PROJECT, skip anything that already exists and never overwrite the project's own files; merge where a step says merge.

## 1. Understand the method (read these in KIT)
- `README.md`: how the pieces fit.
- `templates/CLAUDE-swarm.md`: the rules you will follow when running the swarm.
- `docs/SECURITY_STANDARD.md`: non-negotiable. Every project uses top-tier security.

## 2. Choose the code folders
Look at PROJECT's layout. Decide where backend code lives (e.g. `backend/`, `api/`, `server/`) and where frontend code lives (e.g. `frontend/`, `web/`, `client/`, `app/`). If the project has only one side, leave the other list empty. If it is unclear, ask the user. Write `PROJECT/.swarm.json`:
```json
{"backend": ["<folder>/"], "frontend": ["<folder>/"]}
```

## 3. Copy the swarm into PROJECT
| From KIT | To PROJECT |
| --- | --- |
| `templates/agents/*.md` (12 agents) | `.claude/agents/` |
| `.claude/commands/plan.md`, `run-wo.md`, `swarm.md`, `inspect.md` | `.claude/commands/` |
| `tools/*.py` | `tools/` (if PROJECT already has a `tools/` folder with other files, still copy; the names are swarm-specific) |
| `work-orders/TEMPLATE.md` | `work-orders/TEMPLATE.md` |
| `docs/SECURITY_STANDARD.md` | `docs/SECURITY_STANDARD.md` |
| `docs/lessons.md` | `docs/lessons.md` |
| `swarm.env` | `swarm.env` (holds the upload key: it must never be committed) |
| (create empty) | `docs/design/`, `logs/` |

## 4. Merge settings (do not replace)
- `PROJECT/.claude/settings.json`: add every hook entry from `KIT/.claude/settings.json` to the matching event arrays, keeping any hooks PROJECT already has. Add `"swarm-logs"` to `enabledMcpjsonServers`.
- `PROJECT/.mcp.json`: add the `swarm-logs` server from `KIT/.mcp.json`, keeping existing servers.
- `PROJECT/.gitignore`: add these lines if missing: `swarm.env`, `logs/*.jsonl`, `logs/.pushed.json`, `logs/.push.lock`, `__pycache__/`.
- `PROJECT/CLAUDE.md`: append `KIT/templates/CLAUDE-swarm.md` (create the file if missing), replacing `<backend folders>` and `<frontend folders>` with your choices from step 2.

## 5. Check and hand over
- Run `python tools/smoke_test.py` only if the user asks for a test; otherwise skip it.
- Tell the user, briefly: what you created, the folders you chose, and that they must **start a new Claude Code session** (close and reopen the Claude panel) so the agents, hooks and swarm-logs server load. After that, `/agents` lists the 12 agents.
- Then the method is: `/plan <what to build>` → review the work orders → `/swarm` → `/inspect`. The run shows live in the Swarm Inspector app under this project's folder name.

## When the swarm is already set up
If `PROJECT/.swarm.json` exists, skip setup. Read `PROJECT/CLAUDE.md` and `docs/lessons.md`, then follow the method: plan with the architect, run work orders through the swarms, finish with the inspector. Act as coordinator only: dispatch subagents, never edit application code yourself.
