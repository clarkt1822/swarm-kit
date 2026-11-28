@echo off
rem Opens the swarm project in VS Code and starts the live feed (ChatGPT vault watcher + local dashboard).
cd /d "%~dp0"
if exist vault.path set /p OBSIDIAN_VAULT=<vault.path
start "Swarm live feed" /min python tools\serve.py
start "" code "%~dp0."
