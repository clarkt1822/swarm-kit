"""Local dashboard: python tools/serve.py, then open http://localhost:8765

Shows this project's swarm runs (logs/) and, if the global activity hook is installed,
Claude Code activity from every project (~/.claude-activity). Listens on 127.0.0.1 only.

Optional: watch your Obsidian vault for ChatGPT handoffs.
  set OBSIDIAN_VAULT=C:\\path\\to\\vault          (PowerShell: $env:OBSIDIAN_VAULT="C:\\path\\to\\vault")
  set SWARM_WATCH=CHATGPT,Handoffs.md           (default; folders or files inside the vault)
Any change there is logged as a ChatGPT -> vault event.
"""
import datetime
import json
import os
import subprocess
import sys
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from swarm_events import PROJECT, ROOT, load_records, log_path, to_events

PAGE = os.path.join(ROOT, "dashboard", "index.html")
PORT = int(os.environ.get("SWARM_PORT", "8765"))
VAULT = os.environ.get("OBSIDIAN_VAULT", "")
WATCH = [w.strip() for w in os.environ.get("SWARM_WATCH", "CHATGPT,Handoffs.md").split(",") if w.strip()]


def scan():
    seen = {}
    for w in WATCH:
        p = os.path.join(VAULT, w)
        if os.path.isfile(p):
            seen[w] = os.path.getmtime(p)
        elif os.path.isdir(p):
            for d, _, files in os.walk(p):
                for f in files:
                    if f.endswith(".md"):
                        full = os.path.join(d, f)
                        seen[os.path.relpath(full, VAULT).replace("\\", "/")] = os.path.getmtime(full)
    return seen


def watch_vault():
    before = scan()
    while True:
        time.sleep(5)
        try:
            now = scan()
            changed = [k for k, m in now.items() if before.get(k) != m]
            if changed:
                os.makedirs(os.path.dirname(log_path()), exist_ok=True)
                with open(log_path(), "a", encoding="utf-8") as f:
                    for k in changed:
                        f.write(json.dumps({"ts": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                                            "event": "ExternalWrite", "source": "chatgpt", "path": k,
                                            "uid": uuid.uuid4().hex, "project": PROJECT}) + "\n")
            if changed:
                subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "push.py"), "--quiet"])
            before = now
        except OSError:
            pass


ACT = os.path.join(os.path.expanduser("~"), ".claude-activity")


def act_projects():
    out = []
    if os.path.isdir(ACT):
        for name in os.listdir(ACT):
            folder = os.path.join(ACT, name)
            if not os.path.isdir(folder):
                continue
            files = sorted(f for f in os.listdir(folder) if f.endswith(".jsonl"))
            if files:
                out.append({"name": name, "last": int(os.path.getmtime(os.path.join(folder, files[-1])) * 1000)})
    return sorted(out, key=lambda x: -x["last"])


def act_records(name):
    if name not in {p["name"] for p in act_projects()}:
        return []
    folder = os.path.join(ACT, name)
    lines = []
    for f in sorted(f for f in os.listdir(folder) if f.endswith(".jsonl"))[-2:]:
        with open(os.path.join(folder, f), encoding="utf-8") as fh:
            lines += fh.read().splitlines()
    out = []
    for line in lines[-1500:]:
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out


def watch_state():
    import install_activity as ia
    lock = os.path.join(ACT, "watch.lock")
    running = os.path.exists(lock) and (time.time() - os.path.getmtime(lock)) < 15
    return {"folders": ia.current_folders(), "running": running}


def list_dirs(path):
    home = os.path.expanduser("~")
    path = os.path.abspath(os.path.expanduser(path or home))
    if not os.path.isdir(path):
        path = home
    dirs = []
    try:
        for e in os.scandir(path):
            if e.is_dir(follow_symlinks=False) and not e.name.startswith((".", "$")):
                dirs.append(e.name)
    except OSError:
        pass
    parent = os.path.dirname(path)
    return {"path": path, "parent": parent if parent != path else "", "dirs": sorted(dirs, key=str.lower)[:500]}


def local_host(h):
    # Only answer requests addressed to this machine (blocks DNS-rebinding pages).
    host = (h or "").rsplit(":", 1)[0].strip("[]").lower()
    return host in ("localhost", "127.0.0.1", "::1")


class H(BaseHTTPRequestHandler):
    def do_POST(self):
        if not local_host(self.headers.get("Host")):
            self.send_error(403)
            return
        # Only the dashboard page calls this; the custom header blocks cross-site form posts.
        if urlparse(self.path).path != "/api/watch" or self.headers.get("X-Swarm") != "1":
            self.send_error(404)
            return
        import install_activity as ia
        try:
            body = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 10000)) or b"{}")
        except ValueError:
            body = {}
        path = os.path.abspath(os.path.expanduser(str(body.get("path") or "").strip().strip('"')))
        folders, error = ia.current_folders(), ""
        os.makedirs(ACT, exist_ok=True)
        if body.get("action") == "add":
            if not os.path.isdir(path):
                error = "Folder not found: " + path
            elif path not in folders:
                folders.append(path)
                ia.watch_folders(folders)
            if not error and not watch_state()["running"]:
                ia.start_watcher()
        elif body.get("action") == "remove":
            ia.watch_folders([f for f in folders if f != path])
        elif body.get("action") == "start":
            if folders and not watch_state()["running"]:
                ia.start_watcher()
        out = dict(watch_state(), error=error)
        data = json.dumps(out).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if not local_host(self.headers.get("Host")):
            self.send_error(403)
            return
        url = urlparse(self.path)
        q = parse_qs(url.query)
        data = None
        if url.path == "/api/events":
            data = to_events(load_records(last=3000))
        elif url.path == "/api/info":
            data = {"project": PROJECT, "swarm": bool(load_records(last=1)), "activity": os.path.isdir(ACT)}
        elif url.path == "/api/activity/projects":
            data = act_projects()
        elif url.path == "/api/activity":
            data = act_records((q.get("project") or [""])[0])
        elif url.path == "/api/watch":
            data = watch_state()
        elif url.path == "/api/dirs":
            data = list_dirs((q.get("path") or [""])[0])
        if data is not None:
            body, ctype = json.dumps(data).encode(), "application/json"
        elif url.path in ("/", "/index.html"):
            with open(PAGE, "rb") as f:
                body, ctype = f.read(), "text/html; charset=utf-8"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    if VAULT and os.path.isdir(VAULT):
        threading.Thread(target=watch_vault, daemon=True).start()
        print(f"Watching {', '.join(WATCH)} in {VAULT} for ChatGPT handoffs")
    elif VAULT:
        print(f"OBSIDIAN_VAULT not found: {VAULT}")
    print(f"Swarm Inspector live at http://localhost:{PORT}  (Ctrl+C to stop)")
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
