"""Global Claude Code hook: record what Claude does in ANY project, for the Swarm Inspector's
"Claude activity" view. Installed once by Install-Activity.cmd into ~/.claude/settings.json.

Writes ~/.claude-activity/<project>/<YYYY-MM-DD>.jsonl on this computer only. Nothing is uploaded.
Records: prompts (not their text), each tool Claude uses with a short target (file path relative
to the project, a command's description or first line, a search pattern), subagents, and "finished".
Never blocks Claude: any error exits 0.
"""
import datetime
import json
import os
import re
import sys

HOME = os.path.expanduser("~")
ROOT_DIR = os.path.join(HOME, ".claude-activity")
SECRETISH = re.compile(r"[A-Za-z0-9_\-+/=]{24,}")  # long tokens, keys, hashes


def cat_of(tool):
    if tool in ("Read", "NotebookRead"):
        return "read"
    if tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        return "edit"
    if tool in ("Bash", "PowerShell", "BashOutput", "KillShell", "KillBash"):
        return "run"
    if tool in ("Grep", "Glob", "LS"):
        return "search"
    if tool in ("WebFetch", "WebSearch"):
        return "web"
    if tool in ("Task", "Agent"):
        return "agent"
    if tool.startswith("mcp__"):
        return "mcp"
    return "other"


def rel(path, root):
    p = str(path or "").replace("\\", "/")
    r = root.replace("\\", "/").rstrip("/") + "/"
    if r != "/" and p.lower().startswith(r.lower()):
        return p[len(r):]
    return os.path.basename(p) or p


def clean(text, n=90):
    t = str(text or "").strip().splitlines()[0] if str(text or "").strip() else ""
    return SECRETISH.sub("…", t)[:n]


def target_of(cat, tool, ti, root):
    if cat in ("read", "edit"):
        return rel(ti.get("file_path") or ti.get("notebook_path") or ti.get("path"), root)
    if cat == "run":
        return clean(ti.get("description") or ti.get("command"))
    if cat == "search":
        return clean(ti.get("pattern") or ti.get("path"), 60)
    if cat == "web":
        u = str(ti.get("url") or "")
        return clean(re.sub(r"[?#].*$", "", u) if u else ti.get("query"), 80)  # drop query strings
    if cat == "agent":
        return clean(ti.get("subagent_type") or ti.get("description"), 60)
    if cat == "mcp":
        parts = tool.split("__")
        return clean(" ".join(parts[1:3]) if len(parts) > 2 else tool, 60)
    return clean(tool, 40)


def failed(resp):
    if isinstance(resp, dict):
        if resp.get("is_error") or resp.get("isError") or resp.get("error"):
            return True
        code = resp.get("exit_code", resp.get("exitCode"))
        return isinstance(code, int) and code != 0
    return False


def main():
    d = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
    root = os.environ.get("CLAUDE_PROJECT_DIR") or d.get("cwd") or ""
    project = os.path.basename(root.rstrip("\\/")) or "unknown"
    project = re.sub(r"[^A-Za-z0-9 ._()\-]", "_", project)[:80] or "unknown"
    ev = d.get("hook_event_name")
    rec = {"ts": datetime.datetime.now(datetime.timezone.utc).isoformat(), "event": ev,
           "session": str(d.get("session_id") or "")[:8], "agent": d.get("agent_type") or ""}
    if ev == "PostToolUse":
        tool = d.get("tool_name") or ""
        cat = cat_of(tool)
        rec.update(cat=cat, tool=tool, target=target_of(cat, tool, d.get("tool_input") or {}, root),
                   ok=not failed(d.get("tool_response")))
    elif ev == "UserPromptSubmit":
        rec["cat"] = "prompt"  # the prompt text itself is never recorded
    elif ev == "Stop":
        rec["cat"] = "stop"
    elif ev in ("SubagentStart", "SubagentStop"):
        rec.update(cat="agent", target=d.get("agent_type") or "")
    else:
        return
    folder = os.path.join(ROOT_DIR, project)
    os.makedirs(folder, exist_ok=True)
    day = datetime.datetime.now().strftime("%Y-%m-%d")
    with open(os.path.join(folder, day + ".jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
