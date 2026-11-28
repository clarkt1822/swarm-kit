"""Live dashboard: python tools/serve.py, then open http://localhost:8765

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


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/api/events"):
            body, ctype = json.dumps(to_events(load_records(last=3000))).encode(), "application/json"
        elif self.path in ("/", "/index.html"):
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
