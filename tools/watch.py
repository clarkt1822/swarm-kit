"""Folder watcher for the Swarm Inspector's "Claude activity" view.

Records files created, changed and deleted in the folders listed in ~/.claude-activity/watch.json,
whoever changes them: you, other apps, Claude in a chat, or Claude Code. Each change is filed under
the nearest project folder (one containing .git, .claude, CLAUDE.md, package.json, pyproject.toml or
.swarm.json) in ~/.claude-activity/<project>/<date>.jsonl, on this computer only.

    python tools/watch.py            run in the foreground (Ctrl+C to stop)
    python tools/install_activity.py --watch "C:\\path\\to\\Projects"   add a folder and start at login

Standard library only. Polls every 3 seconds; skips dependency and build folders.
"""
import datetime
import json
import os
import sys
import time

HOME = os.path.expanduser("~")
SELF_MTIME = os.path.getmtime(__file__)
ACT = os.path.join(HOME, ".claude-activity")
CFG = os.path.join(ACT, "watch.json")
LOCK = os.path.join(ACT, "watch.lock")
INTERVAL = 3
MAX_FILES = 30000
BURST = 150  # more changes than this in one pass (git checkout, npm install) become one summary line
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".next", "dist", "build", ".venv", "venv", "env", ".cache",
             "logs", ".idea", ".vscode", "coverage", ".pytest_cache", ".mypy_cache", "target", ".turbo",
             ".svelte-kit", "out", ".parcel-cache", ".gradle", "vendor", ".claude-activity", "Claude outputs"}
SKIP_SUFFIX = (".pyc", ".pyo", ".log", ".tmp", ".swp", ".swx", "~", ".lock", ".crdownload", ".part")
MARKERS = (".git", ".claude", "CLAUDE.md", "package.json", "pyproject.toml", ".swarm.json")


def folders():
    try:
        with open(CFG, encoding="utf-8") as f:
            raw = json.load(f).get("folders", [])
    except (OSError, ValueError):
        return []
    # Expand ~, drop missing folders, duplicates and folders inside another watched folder.
    out, keys = [], []
    for p in sorted((os.path.normpath(os.path.expanduser(str(x))) for x in raw), key=len):
        k = os.path.normcase(p).rstrip(os.sep) + os.sep
        if os.path.isdir(p) and not any(k.startswith(q) for q in keys):
            out.append(p)
            keys.append(k)
    return out


def scan(root):
    snap = {}
    stack = [root]
    while stack and len(snap) < MAX_FILES:
        d = stack.pop()
        try:
            with os.scandir(d) as it:
                for e in it:
                    if e.is_dir(follow_symlinks=False):
                        if e.name not in SKIP_DIRS:
                            stack.append(e.path)
                    elif e.is_file(follow_symlinks=False) and not e.name.endswith(SKIP_SUFFIX):
                        try:
                            st = e.stat()
                            snap[e.path] = (st.st_mtime_ns, st.st_size)
                        except OSError:
                            pass
        except OSError:
            pass
    return snap


_project_cache = {}


def project_of(root, path):
    """Nearest folder at or above the file (up to root) that looks like a project."""
    d = os.path.dirname(path)
    root = os.path.normpath(root)
    walked = []
    while True:
        if d in _project_cache:
            hit = _project_cache[d]
            break
        walked.append(d)
        if any(os.path.exists(os.path.join(d, m)) for m in MARKERS):
            hit = d
            break
        parent = os.path.dirname(d)
        if os.path.normpath(d) == root or parent == d:
            # no marker: the first folder under root, or root itself
            rel = os.path.relpath(path, root).replace("\\", "/")
            first = rel.split("/")[0] if "/" in rel else ""
            hit = os.path.join(root, first) if first else root
            break
        d = parent
    for w in walked:
        _project_cache[w] = hit
    return hit


def safe(name):
    import re
    return re.sub(r"[^A-Za-z0-9 ._()\-]", "_", name)[:80] or "unknown"


def write(project_dir, rec):
    folder = os.path.join(ACT, safe(os.path.basename(project_dir.rstrip("\\/"))))
    os.makedirs(folder, exist_ok=True)
    day = datetime.datetime.now().strftime("%Y-%m-%d")
    with open(os.path.join(folder, day + ".jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def record(root, path, change):
    proj = project_of(root, path)
    rel = os.path.relpath(path, proj).replace("\\", "/")
    write(proj, {"ts": datetime.datetime.now(datetime.timezone.utc).isoformat(), "event": "FileChange",
                 "cat": "file", "change": change, "target": rel, "source": "watch"})


def other_running():
    try:
        return time.time() - os.path.getmtime(LOCK) < INTERVAL * 5
    except OSError:
        return False


def main():
    os.makedirs(ACT, exist_ok=True)
    if other_running():
        print("A watcher is already running.")
        return
    snaps, roots, last_cfg = {}, [], 0
    print("Watching for file changes. Ctrl+C to stop.")
    while True:
        with open(LOCK, "w") as f:
            f.write(str(os.getpid()))
        if time.time() - last_cfg > 10 or not roots:
            roots, last_cfg = folders(), time.time()
            try:  # restart into the new code when this script is updated
                if os.path.getmtime(__file__) != SELF_MTIME:
                    os.execv(sys.executable, [sys.executable, os.path.abspath(__file__)] + sys.argv[1:])
            except OSError:
                pass
            if not roots:
                print("No folders to watch (see ~/.claude-activity/watch.json). Exiting.")
                try:
                    os.remove(LOCK)
                except OSError:
                    pass
                return
            for r in roots:
                if r not in snaps:
                    snaps[r] = scan(r)  # first look is silent
            for r in list(snaps):
                if r not in roots:
                    del snaps[r]
        for r in roots:
            old, new = snaps[r], scan(r)
            created = [p for p in new if p not in old]
            deleted = [p for p in old if p not in new]
            modified = [p for p in new if p in old and new[p] != old[p]]
            changes = [(p, "created") for p in created] + [(p, "modified") for p in modified] + [(p, "deleted") for p in deleted]
            if len(changes) > BURST:
                by_proj = {}
                for p, _ in changes:
                    by_proj.setdefault(project_of(r, p), 0)
                    by_proj[project_of(r, p)] += 1
                for proj, n in by_proj.items():
                    write(proj, {"ts": datetime.datetime.now(datetime.timezone.utc).isoformat(), "event": "FileChange",
                                 "cat": "file", "change": "bulk", "target": f"{n} files changed at once", "source": "watch"})
            else:
                for p, c in changes:
                    record(r, p, c)
            snaps[r] = new
        time.sleep(INTERVAL)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
