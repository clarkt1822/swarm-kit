"""Turn swarm log records into dashboard events. Shared by serve.py, push.py and the MCP server.

Logs live in logs/swarm-YYYY-MM.jsonl (one file per month, kept forever).
"""
import datetime
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_DIR = os.path.join(ROOT, "logs")
PROJECT = os.path.basename(ROOT)

AGENT_NODE = {"architect": "arch", "inspector": "insp"}
for side, hub in (("backend", "be"), ("frontend", "fe")):
    for role, nid in (("builder", "build"), ("tester", "test"), ("security", "sec"), ("qa", "qa"), ("docs", "docs")):
        AGENT_NODE[f"{side}-{role}"] = f"{hub}-{nid}"
OBSIDIAN = "mcp__mcp-obsidian__"
ROLE_NAME = {"build": "build", "test": "tests", "sec": "security", "qa": "QA", "docs": "docs"}
STAGE = {"build": 2, "test": 3, "sec": 4, "qa": 5, "docs": 6}
SEV = {"PASS": "ok", "FAIL": "warn", "WARN": "warn", "CRITICAL": "crit"}
WO_RE = re.compile(r"WO-\d+")
STATUS_RE = re.compile(r"STATUS:\s*(PASS|FAIL|WARN|CRITICAL)\b[\s\-:—]*(.*)")
WO_LINE_RE = re.compile(r"^WO:\s*(WO-\d+)", re.M)
ISSUED_RE = re.compile(r"ISSUED:\s*(WO-\d+)\s+(backend|frontend)", re.I)


def log_path(now=None):
    now = now or datetime.datetime.now()
    return os.path.join(LOG_DIR, f"swarm-{now:%Y-%m}.jsonl")


def log_files():
    """Legacy swarm.jsonl first, then monthly files oldest to newest."""
    legacy = os.path.join(LOG_DIR, "swarm.jsonl")
    return ([legacy] if os.path.exists(legacy) else []) + sorted(glob.glob(os.path.join(LOG_DIR, "swarm-*.jsonl")))


def parse_lines(lines):
    out = []
    for line in lines:
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def load_records(last=None):
    out = []
    for f in log_files():
        with open(f, encoding="utf-8") as fh:
            out.extend(parse_lines(fh))
    return out[-last:] if last else out


def _status(text):
    m = STATUS_RE.findall(text or "")
    return (m[-1][0], m[-1][1].strip()) if m else (None, "")


def _ts(r):
    try:
        return datetime.datetime.fromisoformat(r["ts"])
    except Exception:
        return None


def record_events(r):
    """Dashboard events for one log record (0, 1 or several)."""
    kind, tool = r.get("event"), r.get("tool") or ""
    path = str(r.get("path") or "")[:120]

    if kind == "ExternalWrite":  # ChatGPT (or anything else) changed a watched vault file
        return [{"from": "gpt", "to": "vault", "sev": "info", "msg": f"ChatGPT updated {path}",
                 "wo": (WO_RE.findall(path) or ["None"])[0], "stage": 0, "agent": "chatgpt"}]

    if tool.startswith(OBSIDIAN):  # an agent or the main session used the vault
        actor = AGENT_NODE.get(r.get("inside") or "") or "arch"
        write = any(w in tool for w in ("append", "put", "patch", "delete"))
        return [{"from": actor if write else "vault", "to": "vault" if write else actor, "sev": "info",
                 "msg": f"{'Saved to' if write else 'Read from'} vault: {path or tool.split('__')[-1]}",
                 "wo": "None", "stage": 0, "agent": r.get("inside") or "main"}]

    if kind == "SubagentResult" or (kind == "SubagentStop" and r.get("async_done") and not r.get("pending")):
        kind = "PostToolUse"  # a background agent finished
    elif kind == "PostToolUse" and r.get("async"):
        return []  # background launch: the dispatch was already shown at PreToolUse
    if kind not in ("PreToolUse", "PostToolUse"):
        return []
    node = AGENT_NODE.get(r.get("agent_type") or "")
    if not node:
        return []
    ask = f"{r.get('description', '')} {r.get('prompt', '')}"
    res = r.get("result", "")
    m = WO_LINE_RE.search(res)
    wos = WO_RE.findall(ask)
    wo = m.group(1) if m else (wos[0] if wos else "None")
    agent = r.get("agent_type")

    if node == "arch":
        if kind != "PostToolUse":
            return [{"from": "vault", "to": "arch", "sev": "info", "msg": "Architect planning: " + (r.get("description") or ""),
                     "wo": "None", "stage": 0, "agent": agent}]
        issued = ISSUED_RE.findall(res)
        if not issued:
            return [{"from": "arch", "to": "be", "sev": "info", "msg": "Plan written: " + (r.get("description") or ""),
                     "wo": "None", "stage": 0, "agent": agent}]
        return [{"from": "arch", "to": "be" if s.lower() == "backend" else "fe", "sev": "info",
                 "msg": f"{w} issued", "wo": w, "stage": 1, "agent": agent} for w, s in issued]

    if node == "insp":
        if kind != "PostToolUse":
            return [{"from": "arch", "to": "insp", "sev": "info", "msg": f"Inspector reviewing {wo}",
                     "wo": wo, "stage": 6 if wo != "None" else 0, "agent": agent}]
        st, summ = _status(res)
        return [{"from": "insp", "to": "arch", "sev": SEV.get(st, "info"),
                 "msg": f"{wo}: review {st or 'done'}. {summ}".strip(), "wo": wo,
                 "stage": 7 if wo != "None" else 0, "agent": agent}]

    hub, role = node.split("-", 1)
    if kind == "PreToolUse":
        return [{"from": hub, "to": node, "sev": "info", "msg": f"{r.get('description') or wo} dispatched",
                 "wo": wo, "stage": STAGE[role] - 1, "agent": agent}]
    st, summ = _status(res)
    sev = SEV.get(st, "info")
    return [{"from": node, "to": hub, "sev": sev, "msg": f"{wo}: {ROLE_NAME[role]} {st or 'finished'}. {summ}".strip(),
             "wo": wo, "stage": STAGE[role] if sev == "ok" else STAGE[role] - 1, "agent": agent}]


def to_events(records, with_detail=False):
    ev, prev = [], None
    for i, r in enumerate(records):
        out = record_events(r)
        if not out:
            continue
        t = _ts(r)
        dt = int((t - prev).total_seconds()) if t and prev else 0
        prev = t or prev
        for j, e in enumerate(out):
            e.update({"tok": r.get("tokens", 0) if j == 0 else 0, "dt": dt if j == 0 else 0, "ref": i,
                      "ts": r.get("ts"), "uid": f"{r.get('uid') or r.get('ts')}:{j}",
                      "project": r.get("project") or PROJECT})
            if with_detail and j == 0 and r.get("result"):
                e["detail"] = r["result"][-1500:]
            ev.append(e)
    return ev


if __name__ == "__main__":
    print(json.dumps(to_events(load_records()), indent=1))
