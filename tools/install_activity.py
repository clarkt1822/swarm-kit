"""Install (or remove) Claude activity tracking for the Swarm Inspector.

    python tools/install_activity.py                      install / update the Claude Code hook
    python tools/install_activity.py --watch "<folder>"   also watch a folder for any file changes
    python tools/install_activity.py --unwatch            stop watching folders
    python tools/install_activity.py --remove             remove everything (your logs are kept)

The hook: copies activity_hook.py to ~/.claude-activity/ and adds it to ~/.claude/settings.json
(backed up first to settings.json.bak). Your other settings and hooks are untouched, and running
this again replaces only its own entries.

The watcher: copies watch.py to ~/.claude-activity/, lists folders in watch.json, starts it now,
and on Windows starts it at login (a small file in your Startup folder). On macOS/Linux, add
`python3 ~/.claude-activity/watch.py` to your login items yourself.
"""
import json
import os
import shutil
import subprocess
import sys

HOME = os.path.expanduser("~")
ACT = os.path.join(HOME, ".claude-activity")
SETTINGS = os.path.join(HOME, ".claude", "settings.json")
HOOK = os.path.join(ACT, "activity_hook.py")
WATCH = os.path.join(ACT, "watch.py")
WATCH_CFG = os.path.join(ACT, "watch.json")
HERE = os.path.dirname(os.path.abspath(__file__))
MARK = ".claude-activity"
EVENTS = {"PostToolUse": "*", "UserPromptSubmit": None, "Stop": None, "SubagentStart": None, "SubagentStop": None}
STARTUP = os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs", "Startup",
                       "Swarm Inspector watcher.cmd")


def fwd(p):
    return p.replace("\\", "/")


def load_settings():
    if not os.path.exists(SETTINGS):
        return {}
    with open(SETTINGS, encoding="utf-8") as f:
        text = f.read().strip()
    return json.loads(text) if text else {}


def strip_ours(hooks):
    for ev in list(hooks):
        groups = []
        for g in hooks[ev] or []:
            g = dict(g)
            g["hooks"] = [h for h in g.get("hooks", []) if MARK not in str(h.get("command", ""))]
            if g["hooks"]:
                groups.append(g)
        if groups:
            hooks[ev] = groups
        else:
            del hooks[ev]


def set_hook(install):
    cfg = load_settings()
    if os.path.exists(SETTINGS):
        shutil.copyfile(SETTINGS, SETTINGS + ".bak")
    hooks = cfg.setdefault("hooks", {})
    strip_ours(hooks)
    if install:
        shutil.copyfile(os.path.join(HERE, "activity_hook.py"), HOOK)
        cmd = '"' + fwd(sys.executable) + '" "' + fwd(HOOK) + '"'
        for ev, matcher in EVENTS.items():
            group = {"hooks": [{"type": "command", "command": cmd, "timeout": 10}]}
            if matcher:
                group["matcher"] = matcher
            hooks.setdefault(ev, []).append(group)
    if not hooks:
        cfg.pop("hooks", None)
    os.makedirs(os.path.dirname(SETTINGS), exist_ok=True)
    with open(SETTINGS, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
        f.write("\n")


def watch_folders(folders):
    with open(WATCH_CFG, "w", encoding="utf-8") as f:
        json.dump({"folders": folders}, f, indent=2)


def current_folders():
    try:
        with open(WATCH_CFG, encoding="utf-8") as f:
            return json.load(f).get("folders", [])
    except (OSError, ValueError):
        return []


def pythonw():
    w = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return w if os.name == "nt" and os.path.exists(w) else sys.executable


def start_watcher():
    shutil.copyfile(os.path.join(HERE, "watch.py"), WATCH)
    kw = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "close_fds": True}
    if os.name == "nt":
        kw["creationflags"] = 0x00000008 | 0x00000200 | 0x08000000
        with open(STARTUP, "w", encoding="utf-8") as f:
            f.write('@echo off\r\nstart "" "%s" "%s"\r\n' % (pythonw(), WATCH))
    else:
        kw["start_new_session"] = True
    subprocess.Popen([pythonw(), WATCH], **kw)


def stop_watcher_at_login():
    if os.name == "nt" and os.path.exists(STARTUP):
        os.remove(STARTUP)


def main():
    args = sys.argv[1:]
    os.makedirs(ACT, exist_ok=True)
    if "--remove" in args:
        set_hook(False)
        watch_folders([])
        stop_watcher_at_login()
        print("Removed Claude activity tracking. The watcher stops within a few seconds.")
        print("Your activity logs are still in", ACT, "(delete that folder to erase them).")
        return
    if "--unwatch" in args:
        watch_folders([])
        stop_watcher_at_login()
        print("Stopped watching folders. The Claude Code hook stays on.")
        return
    set_hook(True)
    print("Claude Code hook installed for every project.")
    if "--watch" in args:
        i = args.index("--watch")
        folder = os.path.abspath(os.path.expanduser(args[i + 1])) if i + 1 < len(args) else ""
        if not os.path.isdir(folder):
            print("Folder not found:", folder or "(none given)")
        else:
            folders = current_folders()
            if folder not in folders:
                folders.append(folder)
            watch_folders(folders)
            start_watcher()
            print("Watching for file changes in:")
            for f in folders:
                print("  ", f)
            if os.name == "nt":
                print("The watcher also starts when you log in.")
            else:
                print("To start it at login, add this to your login items:", sys.executable, WATCH)
    print("Logs (this computer only):", ACT)
    if os.path.exists(SETTINGS + ".bak"):
        print("Settings backup:", SETTINGS + ".bak")
    print("Start a new Claude Code session, then pick '<project> · Claude activity' in the Swarm Inspector.")


if __name__ == "__main__":
    main()
