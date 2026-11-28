"""Upload new swarm log lines to Supabase (free tier). Safe to run any time.

log_event.py starts this in the background after each hook, so you never wait on the network.
Run it by hand to backfill: python tools/push.py
Settings come from swarm.env in the project root (git-ignored) or environment variables:
  SWARM_SUPABASE_URL, SWARM_SUPABASE_KEY (publishable key), SWARM_INGEST_KEY
Progress is kept in logs/.pushed.json, so nothing is sent twice (and the database ignores duplicates anyway).
"""
import json
import os
import sys
import time
import urllib.request

from swarm_events import LOG_DIR, ROOT, log_files, parse_lines, to_events

STATE = os.path.join(LOG_DIR, ".pushed.json")
LOCK = os.path.join(LOG_DIR, ".push.lock")


def settings():
    cfg = {}
    p = os.path.join(ROOT, "swarm.env")
    if os.path.exists(p):
        for line in open(p, encoding="utf-8"):
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                cfg[k.strip()] = v.strip().strip('"')
    for k in ("SWARM_SUPABASE_URL", "SWARM_SUPABASE_KEY", "SWARM_INGEST_KEY"):
        cfg[k] = os.environ.get(k, cfg.get(k, ""))
    return cfg


def required(cfg):
    return all(cfg.get(k) for k in ("SWARM_SUPABASE_URL", "SWARM_SUPABASE_KEY", "SWARM_INGEST_KEY"))


def send(cfg, rows):
    req = urllib.request.Request(
        cfg["SWARM_SUPABASE_URL"].rstrip("/") + "/rest/v1/rpc/swarm_ingest",
        data=json.dumps({"p_key": cfg["SWARM_INGEST_KEY"], "p_rows": rows}).encode(),
        headers={"apikey": cfg["SWARM_SUPABASE_KEY"], "Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read() or b"0")


def push(verbose=False):
    cfg = settings()
    if not required(cfg):
        if verbose:
            print("Supabase not configured (swarm.env missing); logs stay local only.")
        return 0
    state = json.load(open(STATE)) if os.path.exists(STATE) else {}
    sent = 0
    for f in log_files():
        name, off = os.path.basename(f), state.get(os.path.basename(f), 0)
        if os.path.getsize(f) <= off:
            continue
        with open(f, "rb") as fh:
            fh.seek(off)
            chunk = fh.read()
        end = chunk.rfind(b"\n") + 1  # only complete lines
        if not end:
            continue
        # Only short summaries leave your laptop. Full agent output stays in the local logs
        # unless you opt in with SWARM_UPLOAD_DETAIL=1 in swarm.env.
        detail = cfg.get("SWARM_UPLOAD_DETAIL") == "1"
        rows = [{k: e[k] for k in ("uid", "ts", "project", "from", "to", "sev", "msg", "wo", "stage", "tok", "agent", "detail") if k in e}
                for e in to_events(parse_lines(chunk[:end].decode("utf-8", "replace").splitlines()), with_detail=detail)]
        for i in range(0, len(rows), 400):
            sent += send(cfg, rows[i:i + 400])
        state[name] = off + end
        with open(STATE, "w") as fh:
            json.dump(state, fh)
    if verbose:
        print(f"Uploaded {sent} new events.")
    return sent


def main():
    verbose = "--quiet" not in sys.argv
    os.makedirs(LOG_DIR, exist_ok=True)
    try:  # one uploader at a time; a stale lock (crash) expires after 2 minutes
        if os.path.exists(LOCK) and time.time() - os.path.getmtime(LOCK) > 120:
            os.remove(LOCK)
        fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return
    try:
        push(verbose)
        time.sleep(1.5)  # catch lines written while we were uploading
        push(False)
    except Exception as e:  # offline, paused project, bad key: try again next hook
        if verbose:
            print(f"Upload failed, will retry next time: {e}")
    finally:
        os.close(fd)
        os.remove(LOCK)


if __name__ == "__main__":
    main()
