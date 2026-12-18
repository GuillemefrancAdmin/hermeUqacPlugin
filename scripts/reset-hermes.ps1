<#
.SYNOPSIS
  Reset the local Hermes Desktop install to a fresh state, to test /uqac init from scratch.

.DESCRIPTION
  Keeps only the model setup: the top-level `model:` and `providers:` blocks of config.yaml, and the .env keys
  those blocks name (key_env). Values of keys are never printed.
  Removes every agent (profile), plugin, skill, session and memory, and forgets the app's saved plugin pane
  choices. Chats (state.db of each agent) and the app storage are copied to a backup folder first.
  Uses only this repository's files, the Hermes CLI and the Hermes Desktop app.

.PARAMETER BackupDir
  Where to copy chats and the app storage. Default: %TEMP%\hermes-reset-<date-time>.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\reset-hermes.ps1
#>
param([string]$BackupDir = (Join-Path $env:TEMP ("hermes-reset-" + (Get-Date -Format "yyyyMMdd-HHmmss"))))

$ErrorActionPreference = "Continue"
$repo = Split-Path -Parent $PSScriptRoot
$h = Join-Path $env:LOCALAPPDATA "hermes"
$appStorage = Join-Path $env:APPDATA "Hermes\Local Storage\leveldb"
if (-not (Test-Path "$h\config.yaml")) { "No Hermes home at $h - nothing to reset."; return }

# 1. What to keep: the model and providers blocks, and the .env keys they name.
$keep = @()
$block = $false
foreach ($line in Get-Content "$h\config.yaml") {
    if ($line -match '^[A-Za-z_]') { $block = $line -match '^(model|providers):' }
    if ($block) { $keep += $line }
}
$envNames = @($keep | Select-String 'key_env:\s*([A-Za-z_][A-Za-z0-9_]*)' | ForEach-Object { $_.Matches[0].Groups[1].Value } | Sort-Object -Unique)
$envLines = @()
if (Test-Path "$h\.env") {
    $envLines = @(Get-Content "$h\.env" | Where-Object { $_ -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=' -and $envNames -contains $Matches[1] })
}
"Keeping: model and providers settings; .env keys: " + $(if ($envNames) { $envNames -join ", " } else { "none" })

# 2. Close the app, back up chats and the app storage.
Get-Process "Hermes Agent" -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep 4
New-Item -ItemType Directory -Force $BackupDir | Out-Null
Copy-Item "$h\state.db*" $BackupDir -Force -ErrorAction SilentlyContinue
foreach ($p in Get-ChildItem "$h\profiles" -Directory -ErrorAction SilentlyContinue | Where-Object { -not $_.Name.StartsWith(".") }) {
    New-Item -ItemType Directory -Force "$BackupDir\$($p.Name)" | Out-Null
    Copy-Item "$($p.FullName)\state.db*" "$BackupDir\$($p.Name)" -Force -ErrorAction SilentlyContinue
}
if (Test-Path $appStorage) { Copy-Item $appStorage "$BackupDir\app-storage" -Recurse -Force }
"Backup: $BackupDir"

# 3. Forget the app's plugin pane choices (needs the app closed).
$pkg = Get-AppxPackage NousResearchInc.HermesAgent | Select-Object -First 1
if ($pkg -and (Test-Path $appStorage)) {
    $env:ELECTRON_RUN_AS_NODE = "1"
    & (Join-Path $pkg.InstallLocation "app\Hermes Agent.exe") (Join-Path $repo "desktop_panes\clear-panes.cjs") $appStorage
    Remove-Item Env:ELECTRON_RUN_AS_NODE
}

# 4. Remove agents, plugins and data.
foreach ($p in (Get-ChildItem "$h\profiles" -Directory -ErrorAction SilentlyContinue | Where-Object { -not $_.Name.StartsWith(".") }).Name) {
    hermes profile delete $p -y 2>$null | Select-String "deleted"
}
hermes gateway stop 2>$null | Select-String "stopped|Stopped"
hermes uninstall --data --yes 2>$null | Out-Null
foreach ($d in "backups", "plugins", "profiles", "desktop-plugins", "plugin-data", "skills", "sessions", "memories", "cron", "kanban") {
    $t = Join-Path $h $d
    if (Test-Path $t) {
        attrib -r "$t\*" /s /d 2>$null | Out-Null
        Remove-Item $t -Recurse -Force -ErrorAction SilentlyContinue
        if (Test-Path $t) { "Could not remove $t" }
    }
}

# 5. Put the model setup back.
New-Item -ItemType Directory -Force $h | Out-Null
$utf8 = New-Object Text.UTF8Encoding($false)
[IO.File]::WriteAllText("$h\config.yaml", (($keep -join "`n") + "`n"), $utf8)
[IO.File]::WriteAllText("$h\.env", $(if ($envLines) { ($envLines -join "`n") + "`n" } else { "" }), $utf8)
$keep = $null; $envLines = $null

"Done. Model: " + (hermes config get model.default 2>$null) + " (" + (hermes config get model.provider 2>$null) + ")"
"Agents: " + $(if (Test-Path "$h\profiles") { (Get-ChildItem "$h\profiles" -Directory | ForEach-Object Name) -join ", " } else { "default only" })
"Open Hermes Desktop, install the UQAC plugin from Hermes Market, restart the app, then type /uqac init."
