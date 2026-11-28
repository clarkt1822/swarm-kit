"""MCP server the Inspector uses to read swarm logs efficiently.

Registered in .mcp.json as "swarm-logs". Needs: pip install mcp
"""
from collections import defaultdict

try:  # mcp 2.x
    from mcp.server.mcpserver import MCPServer as Server
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as Server

from swarm_events import load_records, to_events

mcp = Server("swarm-logs")


import os

CURRENT = os.path.basename((os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()).rstrip("\\/"))


def _events(project=""):
    """Records and events for one project (default: the one Claude Code is in). project="ALL" for every project."""
    p = project or CURRENT
    recs = [r for r in load_records() if p == "ALL" or r.get("project") == p]
    return recs, to_events(recs)


@mcp.tool()
def recent_events(limit: int = 40, wo: str = "", severity: str = "", project: str = "") -> list[dict]:
    """Latest swarm events, newest last. Filter by work order id (WO-101) or severity (info, ok, warn, crit). project defaults to the current one; "ALL" for every project."""
    _, ev = _events(project)
    if wo:
        ev = [e for e in ev if e["wo"] == wo]
    if severity:
        ev = [e for e in ev if e["sev"] == severity]
    return ev[-limit:]


@mcp.tool()
def problems(limit: int = 30, project: str = "") -> list[dict]:
    """Only warnings and critical findings: failed tests, security issues, QA misses."""
    _, ev = _events(project)
    return [e for e in ev if e["sev"] in ("warn", "crit")][-limit:]


@mcp.tool()
def run_summary(project: str = "") -> dict:
    """Per work order: furthest stage, retries, warnings, tokens. Per agent: dispatches and tokens."""
    _, ev = _events(project)
    wo = defaultdict(lambda: {"stage": 0, "retries": 0, "warnings": 0, "critical": 0, "tokens": 0})
    ag = defaultdict(lambda: {"runs": 0, "tokens": 0})
    for e in ev:
        w = wo[e["wo"]]
        w["stage"] = max(w["stage"], e["stage"])
        w["tokens"] += e["tok"]
        w["warnings"] += e["sev"] == "warn"
        w["critical"] += e["sev"] == "crit"
        if e["sev"] in ("warn", "crit") and e["to"] in ("be", "fe"):
            w["retries"] += 1
        a = ag[e.get("agent") or "?"]
        a["tokens"] += e["tok"]
        a["runs"] += e["from"] in ("be", "fe")
    return {"work_orders": dict(wo), "agents": dict(ag), "events": len(ev)}


@mcp.tool()
def full_record(ref: int, project: str = "") -> dict:
    """Full raw log record (prompt and result text) for an event's 'ref' number."""
    recs, _ = _events(project)
    return recs[ref] if 0 <= ref < len(recs) else {"error": "no such record"}


if __name__ == "__main__":
    mcp.run()
