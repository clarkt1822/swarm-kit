"""Claude Code hook: append every subagent dispatch/result and vault access to logs/swarm-YYYY-MM.jsonl,
then start push.py in the background to copy new lines to Supabase.

Wired up in .claude/settings.json. Never blocks Claude: it only appends a line and returns;
any error exits 0.
"""
import datetime
import json
import os
import subprocess
import sys
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from swarm_events import PROJECT, log_path  # noqa: E402


def project_of(d):
    if os.environ.get("SWARM_PROJECT"):
        return os.environ["SWARM_PROJECT"]
    where = os.environ.get("CLAUDE_PROJECT_DIR") or d.get("cwd") or ""
    return os.path.basename(where.rstrip("\\/")) or PROJECT


def text_of(x):
    if x is None:
        return ""
    if isinstance(x, str):
        return x
    if isinstance(x, list):
        return "\n".join(text_of(i) for i in x)
    if isinstance(x, dict):
        for k in ("text", "content", "result", "output"):
            if k in x:
                return text_of(x[k])
        return json.dumps(x)[:4000]
    return str(x)


def tokens_of(x):
    if not isinstance(x, dict):
        return 0
    for k in ("totalTokens", "total_tokens"):
        if isinstance(x.get(k), (int, float)):
            return int(x[k])
    u = x.get("usage")
    if isinstance(u, dict):
        return sum(int(v) for k, v in u.items() if k.endswith("tokens") and isinstance(v, (int, float)))
    return 0


def recent_records(limit=600):
    p = log_path()
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        lines = f.readlines()[-limit:]
    out = []
    for line in lines:
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out


def last_assistant_text(path):
    """Final text an agent wrote, read from its transcript (JSONL)."""
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.readlines()[-300:]
    except (OSError, TypeError):
        return ""
    for line in reversed(lines):
        try:
            o = json.loads(line)
        except ValueError:
            continue
        m = o.get("message") or {}
        if o.get("type") == "assistant" or m.get("role") == "assistant":
            c = m.get("content")
            t = text_of([x for x in c if isinstance(x, dict) and x.get("type") == "text"]) if isinstance(c, list) else text_of(c)
            if t.strip():
                return t
    return ""


def _spawn(args):
    kw = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "close_fds": True}
    if os.name == "nt":
        kw["creationflags"] = 0x00000008 | 0x00000200 | 0x08000000  # detached, new group, no window
    else:
        kw["start_new_session"] = True
    subprocess.Popen([sys.executable] + args, **kw)


def start_finalize(info):
    _spawn([os.path.abspath(__file__), "--finalize", json.dumps(info)])


def finalize(info):
    """Wait for a background agent's final message, then log it as a SubagentResult."""
    text = ""
    for _ in range(12):
        time.sleep(2)
        text = last_assistant_text(info.get("path"))
        if "STATUS:" in text:
            break
    rec = {"uid": uuid.uuid4().hex, "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(),
           "project": info.get("project") or PROJECT, "event": "SubagentResult", "agent_type": info.get("agent_type"),
           "agent_id": info.get("agent_id"), "description": info.get("description", ""), "result": text[-3000:]}
    p = log_path()
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    start_push()


def start_push():
    if not os.path.exists(os.path.join(os.path.dirname(HERE), "swarm.env")) and not os.environ.get("SWARM_INGEST_KEY"):
        return
    kw = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "close_fds": True}
    if os.name == "nt":
        kw["creationflags"] = 0x00000008 | 0x00000200 | 0x08000000  # detached, new group, no window
    else:
        kw["start_new_session"] = True
    subprocess.Popen([sys.executable, os.path.join(HERE, "push.py"), "--quiet"], **kw)


def is_swarm_project(d):
    """Only swarm projects (set up with /swarm-init, so they have .swarm.json) are logged and uploaded.
    Everything else you do in Claude Code stays untouched and off the dashboard."""
    if os.environ.get("SWARM_PROJECT"):
        return True
    where = os.environ.get("CLAUDE_PROJECT_DIR") or d.get("cwd") or ""
    return bool(where) and (os.path.exists(os.path.join(where, ".swarm.json"))
                            or os.path.exists(os.path.join(where, "tools", "swarm_events.py")))


def main():
    d = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
    if not is_swarm_project(d):
        return
    ti = d.get("tool_input") or {}
    resp = d.get("tool_response")
    rec = {
        "uid": uuid.uuid4().hex,
        "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "project": project_of(d) + os.environ.get("SWARM_PROJECT_SUFFIX", ""),
        "event": d.get("hook_event_name"),
        "tool": d.get("tool_name"),
        "path": ti.get("filepath") or ti.get("dirpath") or ti.get("query") or "",
        "session": d.get("session_id"),
        # subagent being dispatched, else the agent this hook fired inside
        "agent_type": ti.get("subagent_type") or d.get("agent_type"),
        "inside": d.get("agent_type"),
        "agent_id": d.get("agent_id"),
        "description": ti.get("description", ""),
        "prompt": (ti.get("prompt") or "")[:2000],
        "result": text_of(resp)[-3000:],
        "tokens": tokens_of(resp),
    }
    # Background (async) agents: the launch returns at once; completion arrives later as SubagentStop,
    # which does not name the agent. Link them up through the agent id.
    if isinstance(resp, dict) and resp.get("status") == "async_launched":
        rec["async"] = True
        rec["launched_id"] = resp.get("agentId")
        rec["result"] = ""
    if rec["event"] == "SubagentStop" and rec["agent_id"]:
        aid = rec["agent_id"]
        recent = recent_records()
        launch = next((r for r in reversed(recent) if r.get("launched_id") == aid), None)
        start = next((r for r in reversed(recent) if r.get("event") == "SubagentStart" and r.get("agent_id") == aid), None)
        rec["agent_type"] = rec["agent_type"] or (start or {}).get("agent_type") or (launch or {}).get("agent_type")
        if launch or start:
            rec["async_done"] = True
            rec["description"] = (launch or {}).get("description", "")
        tpath = d.get("agent_transcript_path") or d.get("transcript_path")
        text = text_of(d.get("last_assistant_message") or last_assistant_text(tpath))
        rec["result"] = text[-3000:]
        if rec.get("async_done") and "STATUS:" not in text:
            # The agent's final message is often saved a moment after this hook fires.
            # A helper waits for it and logs a SubagentResult; this record then shows nothing.
            rec["pending"] = True
            start_finalize({"path": tpath, "agent_id": aid, "agent_type": rec["agent_type"],
                            "description": rec.get("description", ""), "project": rec["project"]})
    p = log_path()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    start_push()


if __name__ == "__main__":
    try:
        if len(sys.argv) > 2 and sys.argv[1] == "--finalize":
            finalize(json.loads(sys.argv[2]))
            sys.exit(0)
        main()
    except Exception:
        pass
    sys.exit(0)
