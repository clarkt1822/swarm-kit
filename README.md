# Swarm kit

An AI dev team in Claude Code: an Opus **architect** writes design docs and work orders, **backend** and **frontend swarms** (builder, tester, security, QA, docs) carry them out on cheaper models, and an Opus **inspector** reads the logs through its own MCP server, reviews the code and saves lessons for the next run. A live dashboard shows it all happening.

```
/plan  ->  architect  ->  work-orders/WO-*.md
/swarm ->  backend swarm  : builder -> tester -> security -> qa -> docs
           frontend swarm : builder -> tester -> security -> qa -> docs   (in parallel)
       ->  inspector -> docs/lessons.md -> architect reads them next time
hooks  ->  logs/swarm.jsonl -> dashboard (live) + swarm-logs MCP (inspector)
```

## One-time setup (Windows)

1. **Claude Code**: install from https://code.claude.com and sign in with your Claude account. On Windows it uses Git Bash, which the hooks rely on.
2. **Python 3.10+** on PATH as `python` (check with `python --version`). If yours is `py`, change `python` to `py` in `.claude/settings.json` and `.mcp.json`.
3. **MCP library** for the inspector's log server:
   ```
   pip install mcp
   ```
4. **Obsidian memory for the architect (optional but recommended)**: register the same mcp-obsidian server you use in Claude Desktop for this project, for example:
   ```
   claude mcp add mcp-obsidian --scope project -e OBSIDIAN_API_KEY=<your key> -- uvx mcp-obsidian
   ```
   Keep the key out of git: if it ends up in `.mcp.json`, use `--scope local` instead.

## Use it

Open a terminal in this folder and run `claude`. The first time, approve the project's hooks and the swarm-logs MCP server when asked.

| Command | What happens |
| --- | --- |
| `/plan a login page with email + password` | Architect writes `docs/design/...md` and work orders |
| `/swarm` | Runs every open work order, backend and frontend in parallel, then a full inspection |
| `/run-wo WO-101 WO-102` | Runs specific orders |
| `/inspect WO-101` | Inspector reviews one order (or `ALL`) and adds lessons |
| `/agents` | Built-in Claude Code view of all the subagents; edit models or prompts here |

## Watch it live: the Swarm Inspector desktop app

Every hook writes a line to `logs/swarm-YYYY-MM.jsonl` (kept forever, one file per month), then a background uploader (`tools/push.py`) copies short event summaries to your own free Supabase project (optional; see *Supabase setup* below). Claude never waits on the network: if you're offline or the project is paused, the upload simply catches up next time.

The Swarm Inspector reads Supabase through your Supabase connector, so it works from anywhere:
- **Desktop icon**: open the Swarm Inspector in the Claude desktop app and press **Install as desktop app** (or Install as app in its menu). It gets its own window and icon; pin it to the taskbar or Start. Turn on alerts there to get a Windows notification for every critical finding.
- **Phone or browser**: the same page, opened from Claude.
- **Project picker**: each Claude Code project logs under its folder name, so one dashboard covers all your projects.

First check, no tokens spent:
```
python tools/smoke_test.py
```
It plays a fake two-order run through the real hooks. Pick the project ending in `-smoke` in the dashboard.

Settings live in `swarm.env` (git-ignored; it holds the upload key). Copy it into each new project along with `.claude/` and `tools/`. To backfill or retry uploads by hand: `python tools/push.py`.

Offline view: `python tools/serve.py` and open http://localhost:8765 (reads the local log files).

Free tier notes: 500 MB of database is several hundred thousand events. A free project pauses after a week with no activity; restore it with one click in Supabase and the uploader sends anything it missed.

### Obsidian and ChatGPT on the dashboard

- **Obsidian**: every time an agent reads or writes the vault through the mcp-obsidian tools, a hook logs it and the Vault node lights up.
- **ChatGPT** has no hooks, so the server watches the vault instead. Point it at your vault before starting it (PowerShell):
  ```
  $env:OBSIDIAN_VAULT="C:\path\to\your\vault"
  python tools/serve.py
  ```
  Any change in the vault's `CHATGPT` folder or `Handoffs.md` shows as ChatGPT handing off to the vault. To watch other places, set `SWARM_WATCH`, for example `$env:SWARM_WATCH="CHATGPT,Handoffs.md,SHARED"`. The architect checks those same places when it plans.
- Chats in the Claude app don't report live; only Claude Code sessions do. Anything they write to a watched folder still shows up.

## How the pieces fit

- `.claude/agents/` holds the 12 subagents. Models: architect and inspector on Opus, builders on Sonnet, the rest on Haiku. Change a model on the `model:` line.
- `.claude/commands/` holds the slash commands. `run-wo.md` is the pipeline: retry limits, what happens on FAIL or CRITICAL, and parallel dispatch.
- `.claude/settings.json` hooks call `tools/log_event.py` whenever a subagent is dispatched or returns, or anything touches the Obsidian vault.
- Every agent ends its reply with `WO:` and `STATUS: PASS | FAIL | WARN | CRITICAL`. The coordinator routes on that, and the dashboard colours on it.
- `tools/swarm_logs_mcp.py` gives the inspector `run_summary`, `recent_events`, `problems` and `full_record`, so it reads structured events instead of raw transcripts.
- `work-orders/TEMPLATE.md` is the work order format. Shared API contracts let the two swarms work in parallel without stepping on each other.

## Adding a swarm

Copy the five `backend-*.md` agents to, say, `mobile-*.md`, change the names and folder, add `mobile` to `AGENT_NODE` in `tools/swarm_events.py`, and add a hub for it in the dashboard's `NODES` list.

## Using the swarm in another project

Open any project in VS Code and tell Claude:

> We're using the swarm for this project. Read <path to this kit>\SWARM.md and set it up.

To make that just "swarm kit", add one line to your personal `~/.claude/CLAUDE.md`:

```
When I say "swarm kit" in any project, read <path to this kit>/SWARM.md and follow it.
```

Claude copies the agents, commands, hooks and security standard into that project, picks the backend and frontend folders, and tells you to reopen the Claude panel. Then `/plan` and `/swarm`. Only projects set up this way are logged and uploaded; the rest of your Claude Code work is untouched.

## Supabase setup (optional, for live and remote viewing)

Without Supabase everything still works locally: logs stay in `logs/` and `python tools/serve.py` shows them at http://localhost:8765.

1. Create a free project at supabase.com.
2. Run `supabase/schema.sql` in its SQL editor. It creates the events table (row level security on, no direct access) and a key-checked `swarm_ingest` function, and generates an ingest key.
3. Read the key with `select v from private.config where k = 'ingest_key';`
4. Copy `swarm.env.example` to `swarm.env` and fill in your project URL, publishable key and ingest key. `swarm.env` is git-ignored.

Only short summaries are uploaded (for example "WO-001: tests FAIL. 1 test failing"). Full agent output stays in your local logs unless you set `SWARM_UPLOAD_DETAIL=1`.

## Security

Every project set up with the kit follows `docs/SECURITY_STANDARD.md` (OWASP Top 10 and ASVS Level 2 baseline). Security auditors can block a work order, agents can't approve their own exceptions, and the main session can't edit application code in swarm projects (a hook enforces it). Keep Claude Code's permission prompts on for real projects.

## License

MIT
