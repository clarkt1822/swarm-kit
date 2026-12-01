@echo off
rem Show everything Claude does in the Swarm Inspector: a Claude Code hook for every project,
rem plus an optional folder watcher for any file changes. Everything stays on this PC.
rem Remove later with: python tools\install_activity.py --remove
echo.
echo Optional: a folder to watch for ANY file changes (you, other apps, Claude in a chat).
echo Example: %USERPROFILE%\Documents\Dev\Projects
set "WATCH="
set /p "WATCH=Folder to watch (leave blank to skip): "
if "%WATCH%"=="" (
  python "%~dp0tools\install_activity.py"
) else (
  python "%~dp0tools\install_activity.py" --watch "%WATCH%"
)
echo.
pause
