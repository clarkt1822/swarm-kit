# Swarm Kit + Swarm Inspector

Run Claude Code as an AI dev team, and watch it work.

- **Swarm Kit** turns any project into an agent swarm. An Opus **architect** plans the feature and splits it into work orders. **Backend** and **frontend swarms** (builder, tester, security, QA, docs) carry them out in parallel on cheaper models. An Opus **inspector** reviews the run through its own MCP server and writes lessons for the next one.
- **Swarm Inspector** is a live 3D dashboard with two views:
  - **Swarm:** every agent handoff, work orders moving through build → test → security → QA → docs → review.
  - **Claude activity:** everything Claude Code does in *any* project: prompts, files read and edited, commands, searches, web lookups and subagents, plus (optionally) any file change in folders you choose, from any source.

```
/plan  ->  architect  ->  work-orders/WO-*.md
/swarm ->  backend swarm  : builder -> tester -> security -> qa -> docs
           frontend swarm : builder -> tester -> security -> qa -> docs   (in parallel)
       ->  inspector -> docs/lessons.md -> architect reads them next time
hooks  ->  logs/ and ~/.claude-activity/  ->  Swarm Inspector (live)
```

Works on Windows, macOS and Linux. Written and tested mostly on Windows.

---

## Requirements

- [Claude Code](https://code.claude.com), signed in. On Windows it needs Git for Windows (Git Bash), which the hooks also use.
- Python 3.10 or newer. Check with `python --version` (on macOS/Linux, often `python3`).
- Optional: a free [Supabase](https://supabase.com) project, to view swarm runs from other devices.
- Optional: an Obsidian vault with the `mcp-obsidian` server, as long-term memory for the architect.

## Quick start (10 minutes)

**1. Get the kit**
```
git clone https://github.com/clarkt1822/swarm-kit.git
cd swarm-kit
pip install mcp
```

**2. Turn on Claude activity tracking** (once per computer)

Windows: double-click `Install-Activity.cmd` (or run it in a terminal). It asks for an optional folder to watch, for example `C:\Users\<you>\Documents\Dev\Projects`.

macOS/Linux:
```
python3 tools/install_activity.py --watch ~/Projects     # leave off --watch to skip folder watching
```
This adds a hook to your personal Claude Code settings (backed up first) and, if you chose a folder, starts the watcher. Then **start a new Claude Code session**, since hooks load at session start.

**3. Open the dashboard**
```
python tools/serve.py
```
Open http://localhost:8765 and leave the terminal running. Use Claude Code in any project, and pick **`<project> · Claude activity`** from the dropdown.

**4. Run a swarm in a project**

Open the project in Claude Code and say:
> We're using the swarm for this project. Read `<path to this kit>/SWARM.md` and set it up.

Claude copies the agents, commands, hooks and security standard into the project, then asks you to restart the session. After that:

| Command | What happens |
| --- | --- |
| `/plan <what to build>` | The architect writes a design doc and work orders, then shows them to you |
| `/swarm` | Runs every open work order, backend and frontend in parallel, then a full inspection |
| `/run-wo WO-101 WO-102` | Runs specific work orders |
| `/inspect WO-101` | The inspector reviews one order (or `ALL`) and adds lessons |
| `/agents` | Claude Code's own list of the 12 agents |

Review the work orders after `/plan` before you run `/swarm`. They're plain files in `work-orders/` that you can edit or delete.

**Shortcut:** add this line to `~/.claude/CLAUDE.md`, and then just say "swarm kit" in any project:
```
When I say "swarm kit" in any project, read <path to this kit>/SWARM.md and follow it.
```

**No-tokens test:** `python tools/smoke_test.py` plays a fake swarm run through the real hooks, so you can check the dashboard before spending anything.

## The dashboard

`python tools/serve.py` serves the dashboard at http://localhost:8765 (this computer only). The dropdown lists:

| Entry | Shows | Source |
| --- | --- | --- |
| `<project> · swarm (local logs)` | Swarm runs in the folder serve.py is in | `logs/` |
| `<project> · Claude activity` | Everything Claude Code does in that project, plus watched file changes | `~/.claude-activity/` |
| `<project> · swarm` | Swarm runs from any machine | Supabase (optional, see below) |

**Reading the graph**
- **Swarm view:** the architect at the centre, the inspector, your vault and ChatGPT, and a ring of five workers around each swarm.
- **Claude activity view:** Claude at the centre and "You" above it, with a ring for Reading, Editing, Terminal, Search, Web, Subagents and Tools. Each subagent becomes its own node next to "Subagents", so swarm agents show their own edits and commands. The **Outside Claude Code** node is file changes from the watcher that Claude Code didn't make: you, other apps, or Claude in a chat window. If Claude Code already reported an edit, the watcher's copy is hidden.
- **Colours:** blue is info, teal passed, amber a warning or failed command, pink critical.

**Watched folders:** the panel under the work orders/files table lists the folders the watcher covers. Click **Browse…** to pick a folder (or paste a path), and remove folders there; changes are picked up within about 10 seconds, and **Start watcher** appears if it isn't running.

Drag to spin, scroll or pinch to zoom, and tap a node for details. **Play**, **Step** and the timeline replay the run.

**As a desktop app (optional):** in the Claude desktop app you can publish `dashboard/index.html` as an artifact, install it as an app, and allow it to read files. It then shows Claude activity without serve.py. For the Supabase swarm view, set `SB` near the bottom of the file to your project ref.

## Optional: Supabase (swarm runs from anywhere)

Without Supabase everything works locally. With it, swarm runs from every machine land in one place.

1. Create a free project and run `supabase/schema.sql` in its SQL editor. It creates a locked-down events table (row level security on, no direct access) and a key-checked `swarm_ingest` function, and generates an ingest key.
2. Read the key: `select v from private.config where k = 'ingest_key';`
3. Copy `swarm.env.example` to `swarm.env` and fill in the project URL, publishable key and ingest key. Copy `swarm.env` into each swarm project; it's git-ignored.

Swarm hooks append to `logs/swarm-YYYY-MM.jsonl` and a background uploader (`tools/push.py`) sends short summaries, never full agent output unless you set `SWARM_UPLOAD_DETAIL=1`. Claude never waits on the network; failed uploads retry next time. A free project pauses after a week idle: restore it in Supabase and the uploader catches up.

## Optional: Obsidian and ChatGPT

- **Obsidian:** register the `mcp-obsidian` server for Claude Code (`claude mcp add mcp-obsidian --scope local -e OBSIDIAN_API_KEY=<key> -- uvx mcp-obsidian`; on Windows PowerShell use `claude.cmd`). The architect then recalls notes before planning, and the inspector saves lessons to the vault. Vault reads and writes show on the dashboard.
- **ChatGPT handoffs:** set `OBSIDIAN_VAULT` to your vault path before `python tools/serve.py`. Changes to the vault's `CHATGPT` folder or `Handoffs.md` then show as ChatGPT handing off to the vault, and the architect checks those places when it plans. Watch other places with `SWARM_WATCH`, e.g. `CHATGPT,Handoffs.md,SHARED`.

## Privacy and security

- **Claude activity stays on your computer.** It lives in `~/.claude-activity/<project>/<date>.jsonl` and is never uploaded. Prompt text is never recorded. Commands keep only their description or first line, with long tokens blanked out, and web addresses lose their query strings.
- **The folder watcher** records file names and whether they were created, changed or deleted. It never reads file contents, and it skips dependency and build folders (`node_modules`, `.git`, `venv`, `dist` and similar).
- **Every swarm project follows `docs/SECURITY_STANDARD.md`**, an OWASP Top 10 and ASVS Level 2 baseline:
  - security auditors can block a work order;
  - agents can't approve their own exceptions;
  - a hook stops the main session from editing application code itself.
- Keep Claude Code's permission prompts on for real projects (Shift+Tab cycles modes), since builders can run commands.
- Never commit `swarm.env`. It's in `.gitignore`.

## Uninstall

```
python tools/install_activity.py --unwatch    # stop the folder watcher only
python tools/install_activity.py --remove     # remove the hook and the watcher
```
Your settings are restored from their current state minus the kit's entries (a backup is kept as `~/.claude/settings.json.bak`). Delete `~/.claude-activity` to erase the logs. To remove the swarm from a project, delete its `.claude/agents`, `.claude/commands`, `tools`, `.swarm.json` and the "Swarm" section of its `CLAUDE.md`.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| A project doesn't appear under "Claude activity" | Start a **new** Claude Code session after installing. Check that `~/.claude-activity/<project>/` gets a file. |
| `python` not found (macOS/Linux) | The activity hook uses the Python you installed it with. For swarm projects, change `python` to `python3` in `.claude/settings.json` and `.mcp.json`. |
| Outside changes don't show | The watcher only runs if you gave a folder. On Windows it starts at login; otherwise run `python tools/watch.py`. Check `~/.claude-activity/watch.json`. |
| Changes show under an unexpected project name | Activity is grouped by the nearest folder with `.git`, `package.json`, `CLAUDE.md` or similar, so a subfolder with its own `package.json` (or a worktree) appears under its own name. |
| Cloud sessions (claude.ai/code) don't show | They run on Anthropic's servers, not your disk. You'll see their changes once you pull them into a watched folder. |
| Swarm runs show "finished" with no pass/fail | The agent's last message must end with `WO:` and `STATUS:` lines (the agent prompts ask for this). |
| Dashboard empty at http://localhost:8765 | Keep `serve.py` running; run `python tools/smoke_test.py` to generate test data. |
| `claude mcp add ... -- ...` fails in PowerShell | Use `claude.cmd` so PowerShell doesn't swallow the `--`. |

## What's in the kit

| Path | What it is |
| --- | --- |
| `SWARM.md` | Setup instructions Claude follows to add the swarm to a project |
| `templates/agents/` | The 12 agents: architect, inspector, and builder, tester, security, QA and docs for each swarm |
| `.claude/commands/` | `/plan`, `/swarm`, `/run-wo`, `/inspect` |
| `templates/CLAUDE-swarm.md` | The swarm rules added to a project's `CLAUDE.md` |
| `docs/SECURITY_STANDARD.md` | The security standard every swarm project follows |
| `work-orders/TEMPLATE.md` | The work-order format |
| `tools/log_event.py`, `tools/swarm_events.py` | Swarm logging hook and event conversion |
| `tools/guard.py` | Hook that keeps the main session from editing application code |
| `tools/swarm_logs_mcp.py` | MCP server the inspector uses to read runs |
| `tools/push.py`, `supabase/schema.sql` | Optional Supabase upload |
| `tools/activity_hook.py`, `tools/watch.py`, `tools/install_activity.py` | Claude activity tracking and folder watcher |
| `tools/serve.py`, `dashboard/index.html` | The Swarm Inspector dashboard |
| `tools/smoke_test.py` | Fake run for testing without tokens |
| `Install-Activity.cmd`, `Setup.cmd`, `Start Swarm.cmd` | Windows helpers |

## License

MIT
