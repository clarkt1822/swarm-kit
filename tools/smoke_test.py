"""End-to-end check without spending tokens: python tools/smoke_test.py

Feeds a short fake swarm run through the real hook script (log_event.py), so it lands in
logs/, uploads to Supabase, and plays on the dashboard under the project name "swarm-smoke".
"""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

RUN = [
    ("PostToolUse", "mcp__mcp-obsidian__obsidian_simple_search", {"query": "smoke test"}, "architect", None),
    ("PostToolUse", "Agent", {"subagent_type": "architect", "description": "Plan: smoke test"}, None,
     "ISSUED: WO-001 backend\nISSUED: WO-002 frontend\nSTATUS: PASS - smoke plan"),
    ("PreToolUse", "Agent", {"subagent_type": "backend-builder", "description": "WO-001 build"}, None, None),
    ("PreToolUse", "Agent", {"subagent_type": "frontend-builder", "description": "WO-002 build"}, None, None),
    ("PostToolUse", "Agent", {"subagent_type": "backend-builder", "description": "WO-001 build"}, None, "WO: WO-001\nSTATUS: PASS - endpoint added"),
    ("PostToolUse", "Agent", {"subagent_type": "frontend-builder", "description": "WO-002 build"}, None, "WO: WO-002\nSTATUS: PASS - screen added"),
    ("PostToolUse", "Agent", {"subagent_type": "backend-tester", "description": "WO-001 test"}, None, "WO: WO-001\nSTATUS: FAIL - 1 test failing"),
    ("PostToolUse", "Agent", {"subagent_type": "backend-builder", "description": "WO-001 build retry 1"}, None, "WO: WO-001\nSTATUS: PASS - fixed"),
    ("PostToolUse", "Agent", {"subagent_type": "backend-tester", "description": "WO-001 test retry 1"}, None, "WO: WO-001\nSTATUS: PASS - 8 tests pass"),
    ("PostToolUse", "Agent", {"subagent_type": "frontend-tester", "description": "WO-002 test"}, None, "WO: WO-002\nSTATUS: PASS - 5 tests pass"),
    ("PostToolUse", "Agent", {"subagent_type": "backend-security", "description": "WO-001 security"}, None, "WO: WO-001\nSTATUS: CRITICAL - smoke-test critical finding (fake)"),
    ("PostToolUse", "Agent", {"subagent_type": "backend-security", "description": "WO-001 security retry 1"}, None, "WO: WO-001\nSTATUS: PASS - clean"),
    ("PostToolUse", "Agent", {"subagent_type": "frontend-security", "description": "WO-002 security"}, None, "WO: WO-002\nSTATUS: PASS - clean"),
    ("PostToolUse", "Agent", {"subagent_type": "backend-qa", "description": "WO-001 qa"}, None, "WO: WO-001\nSTATUS: PASS - criteria met"),
    ("PostToolUse", "Agent", {"subagent_type": "frontend-qa", "description": "WO-002 qa"}, None, "WO: WO-002\nSTATUS: PASS - criteria met"),
    ("PostToolUse", "Agent", {"subagent_type": "backend-docs", "description": "WO-001 docs"}, None, "WO: WO-001\nSTATUS: PASS - docs updated"),
    ("PostToolUse", "Agent", {"subagent_type": "frontend-docs", "description": "WO-002 docs"}, None, "WO: WO-002\nSTATUS: PASS - docs updated"),
    ("PostToolUse", "Agent", {"subagent_type": "inspector", "description": "Inspect WO-001"}, None, "WO: WO-001\nSTATUS: WARN - add error-path tests to work orders"),
    ("PostToolUse", "mcp__mcp-obsidian__obsidian_append_content", {"filepath": "lessons/smoke.md"}, "inspector", None),
    ("PostToolUse", "Agent", {"subagent_type": "inspector", "description": "Inspect WO-002"}, None, "WO: WO-002\nSTATUS: PASS - clean"),
]

env = dict(os.environ, CLAUDE_PROJECT_DIR=ROOT, SWARM_PROJECT="swarm-smoke")
for event, tool, ti, inside, result in RUN:
    payload = {"hook_event_name": event, "tool_name": tool, "tool_input": ti}
    if inside:
        payload["agent_type"] = inside
    if result:
        payload["tool_response"] = result
    subprocess.run([sys.executable, os.path.join(HERE, "log_event.py")], input=json.dumps(payload).encode(), env=env)
    print(f"{event:12} {ti.get('description') or ti.get('query') or ti.get('filepath')}")
    time.sleep(1.2)

time.sleep(2)
subprocess.run([sys.executable, os.path.join(HERE, "push.py")], env=env)
print("Done. Open Swarm Inspector and pick the project swarm-smoke.")
