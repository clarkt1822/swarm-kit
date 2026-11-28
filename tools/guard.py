"""Claude Code PreToolUse hook: in swarm projects the main session coordinates, the swarm builds.

Active only in projects that have a .swarm.json (written by /swarm-init). Blocks the main session
(not a subagent) from editing files in the backend/frontend folders listed there, so code changes
go through the builder agents. Exit code 2 blocks the call and tells Claude why.
Set SWARM_ALLOW_DIRECT=1 to switch it off for a session.
"""
import json
import os
import sys


def main():
    if os.environ.get("SWARM_ALLOW_DIRECT") == "1":
        return 0
    d = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
    if d.get("agent_type"):  # inside a subagent: allowed
        return 0
    root = (os.environ.get("CLAUDE_PROJECT_DIR") or d.get("cwd") or "").replace("\\", "/").rstrip("/")
    cfg = os.path.join(root, ".swarm.json")
    if not root or not os.path.exists(cfg):
        return 0  # not a swarm project: normal Claude Code
    with open(cfg, encoding="utf-8") as f:
        c = json.load(f)
    dirs = [x.replace("\\", "/").strip("/") + "/" for x in (c.get("backend", []) + c.get("frontend", [])) if x]
    ti = d.get("tool_input") or {}
    path = str(ti.get("file_path") or ti.get("notebook_path") or "").replace("\\", "/")
    rel = path[len(root) + 1:] if path.lower().startswith(root.lower() + "/") else path
    if any(rel.startswith(x) for x in dirs):
        sys.stderr.write(
            "Blocked: in a swarm project the main session coordinates and does not edit application code. "
            "Dispatch the backend-builder or frontend-builder subagent for this work order (see /run-wo).")
        return 2
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
