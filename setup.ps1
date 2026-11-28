# One-time setup for the swarm kit. Run with: Setup.cmd (double-click)
# Safe to run again: every step checks before it changes anything.
$ErrorActionPreference = 'Continue'
$root = $PSScriptRoot
Set-Location $root

function Step($n, $text) { Write-Host "`n[$n/5] $text" -ForegroundColor Cyan }

Step 1 'Python packages'
python -m pip install --quiet --disable-pip-version-check mcp
if ($LASTEXITCODE -ne 0) { Write-Host 'pip failed: is Python installed and on PATH?' -ForegroundColor Red }

Step 2 'Obsidian vault for Claude Code'
$claude = Get-Command claude.cmd -ErrorAction SilentlyContinue
if (-not $claude) { $claude = Get-Command claude -ErrorAction SilentlyContinue }
$cfgPath = Join-Path $env:APPDATA 'Claude\claude_desktop_config.json'
if (-not $claude) {
    Write-Host 'Claude Code command not found; skipping. Install Claude Code, then run Setup again.' -ForegroundColor Yellow
} elseif (-not (Test-Path $cfgPath)) {
    Write-Host 'Claude desktop config not found; skipping Obsidian.' -ForegroundColor Yellow
} else {
    $obs = (Get-Content $cfgPath -Raw | ConvertFrom-Json).mcpServers.'mcp-obsidian'
    $existing = & $claude.Source mcp list 2>$null | Out-String
    if (-not $obs) {
        Write-Host 'No mcp-obsidian server in the Claude desktop app; skipping.' -ForegroundColor Yellow
    } elseif ($existing -match 'mcp-obsidian') {
        Write-Host 'Already connected.'
    } else {
        $envArgs = @()
        foreach ($p in $obs.env.PSObject.Properties) { $envArgs += '-e'; $envArgs += "$($p.Name)=$($p.Value)" }
        & $claude.Source mcp add mcp-obsidian --scope local @envArgs '--' $obs.command @($obs.args)
    }
}

Step 3 'Find your Obsidian vault (for ChatGPT handoffs)'
$obsJson = Join-Path $env:APPDATA 'obsidian\obsidian.json'
if (Test-Path $obsJson) {
    $vaults = (Get-Content $obsJson -Raw | ConvertFrom-Json).vaults.PSObject.Properties.Value
    $vault = $vaults | Sort-Object -Property ts -Descending | Select-Object -First 1
    if ($vault) { Set-Content -Path (Join-Path $root 'vault.path') -Value $vault.path -NoNewline; Write-Host "Vault: $($vault.path)" }
} else { Write-Host 'Obsidian vault list not found; ChatGPT watcher will be off.' -ForegroundColor Yellow }

Step 4 'Desktop shortcut'
$desktop = [Environment]::GetFolderPath('Desktop')
$lnk = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $desktop 'Swarm.lnk'))
$lnk.TargetPath = Join-Path $root 'Start Swarm.cmd'
$lnk.WorkingDirectory = $root
$lnk.WindowStyle = 7
$code = Get-Command code -ErrorAction SilentlyContinue
if ($code) { $lnk.IconLocation = (Join-Path (Split-Path (Split-Path $code.Source)) 'Code.exe') + ',0' }
$lnk.Description = 'Open the swarm project in VS Code and start the live feed'
$lnk.Save()
Write-Host "Created 'Swarm' on your desktop."

Step 5 'Smoke test (fake run, no tokens)'
python tools\smoke_test.py

Write-Host "`nAll set. Double-click 'Swarm' on your desktop to start working." -ForegroundColor Green
Write-Host "Open the Swarm Inspector app and pick the project ending in -smoke to see the test run."
