<#
.SYNOPSIS
  Installs the hermesCustom setup on a PC that already has Hermes Agent:
  Projects Hub (with the local changes) + SourceBook, the project-kickoff skill,
  the researcher profile, and the shared time-limit settings.

.DESCRIPTION
  Run from a clone of this repository, in a normal PowerShell window (not as admin):
    git clone <this repo> D:\Github\hermesCustom
    D:\Github\hermesCustom\scripts\Install-HermesCustom.ps1 -ProjectsRoot "D:\Github\hermesProject"

  Safe to run again: each step checks what is already in place.
  Hermes asks you to approve each plugin's permissions during the plugin step: that is expected.
  Never copies keys or passwords. Each user sets their own model afterwards (see the end of the run).

.PARAMETER ProjectsRoot   Folder where new projects are created. Asked if not given.
.PARAMETER WithExtras     Also install the optional display plugins (pack\hermes-pack-extras.yaml).
.PARAMETER SkipPlugins    Skip the plugin step (Projects Hub, SourceBook).
.PARAMETER ResearcherProfile  Name of the researcher profile to install (default: researcher).
.PARAMETER SettingsProfiles   Profiles that get settings\config-set.txt (default: default + researcher).
#>
param(
  [string]   $ProjectsRoot,
  [switch]   $WithExtras,
  [switch]   $SkipPlugins,
  [string]   $ResearcherProfile = 'researcher',
  [string[]] $SettingsProfiles
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot -Parent
if (-not $SettingsProfiles) { $SettingsProfiles = @('default', $ResearcherProfile) }
$DefaultRoot = 'D:\Github\hermesProject'   # the root written in the skill files

function Write-Step($text) { Write-Host "`n== $text" -ForegroundColor Cyan }
function Test-LinkTo($path, $target) {
  $item = Get-Item $path -Force -ErrorAction SilentlyContinue
  return $item -and $item.LinkType -and ((Resolve-Path $item.Target).Path -eq (Resolve-Path $target).Path)
}
function New-Link($path, $target) {
  if (Test-LinkTo $path $target) { Write-Host "already linked  $path"; return }
  if (Test-Path $path) {
    $backup = "$path.before-hermesCustom-$(Get-Date -Format yyyyMMdd-HHmmss)"
    Move-Item $path $backup
    Write-Host "moved aside     $path -> $backup"
  }
  New-Item -ItemType Directory -Force -Path (Split-Path $path -Parent) | Out-Null
  New-Item -ItemType Junction -Path $path -Target $target | Out-Null
  Write-Host "linked          $path -> $target"
}

# 0. Checks -------------------------------------------------------------------
Write-Step 'Checks'
foreach ($tool in 'hermes', 'git') {
  if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) { throw "'$tool' is not on PATH. Install it, open a new PowerShell window, and run this again." }
}
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { Write-Warning "'python' is not on PATH: the kickoff skill's helper scripts need it." }
$HermesHome = if ($env:HERMES_HOME) { $env:HERMES_HOME }
              elseif (Test-Path (Join-Path $env:LOCALAPPDATA 'hermes')) { Join-Path $env:LOCALAPPDATA 'hermes' }
              else { Join-Path $HOME '.hermes' }
if (-not (Test-Path (Join-Path $HermesHome 'config.yaml'))) { throw "No Hermes home found at $HermesHome. Start Hermes once, then run this again." }
Write-Host "Hermes home: $HermesHome"
Write-Host "Repository:  $repo"

if (-not $ProjectsRoot) {
  $answer = Read-Host "Folder for new projects [$DefaultRoot]"
  $ProjectsRoot = if ($answer) { $answer } else { $DefaultRoot }
}
$ProjectsRoot = $ProjectsRoot.TrimEnd('\', '/')
New-Item -ItemType Directory -Force -Path $ProjectsRoot | Out-Null
Write-Host "Projects:    $ProjectsRoot"

# 1. Plugins ------------------------------------------------------------------
if (-not $SkipPlugins) {
  Write-Step 'Plugins: Projects Hub and SourceBook'
  $pluginLink = Join-Path $HermesHome 'plugins\projects-hub'
  $pluginRepo = Join-Path $repo 'plugins\projects-hub'
  & hermes plugins pack install (Join-Path $repo 'pack\hermes-pack.yaml')
  if ($LASTEXITCODE -ne 0) { throw 'Plugin pack install failed (see above).' }

  if (Test-LinkTo $pluginLink $pluginRepo) {
    Write-Host 'Projects Hub already runs from the repository.'
  } else {
    if (-not (Test-Path $pluginLink)) { throw "Projects Hub was not installed at $pluginLink." }
    if (Test-Path $pluginRepo) { throw "$pluginRepo already exists: move it away, then run this again." }
    Move-Item $pluginLink $pluginRepo
    $patch = Join-Path $repo 'plugins\projects-hub.local.patch'
    if (Test-Path (Join-Path $pluginRepo '.git')) {
      git -C $pluginRepo checkout -q -b local
      git -C $pluginRepo apply --whitespace=nowarn $patch
      if ($LASTEXITCODE -ne 0) { throw 'The local changes do not apply to this Projects Hub version.' }
      git -C $pluginRepo add -A -- dashboard desktop
      git -C $pluginRepo -c user.name=hermesCustom -c user.email=hermescustom@localhost commit -q -m 'Local changes from hermesCustom (projects-hub.local.patch)'
      Add-Content (Join-Path $pluginRepo '.git\info\exclude') ".hermes-catalog.json`n.hermes-project/`n__pycache__/"
    } else {
      Push-Location $pluginRepo; try { git apply --whitespace=nowarn $patch } finally { Pop-Location }
      if ($LASTEXITCODE -ne 0) { throw 'The local changes do not apply to this Projects Hub version.' }
    }
    New-Link $pluginLink $pluginRepo
    Write-Host 'Projects Hub: local changes applied; Hermes updates no longer touch it.'
  }
  if ($WithExtras) {
    & hermes plugins pack install (Join-Path $repo 'pack\hermes-pack-extras.yaml')
    if ($LASTEXITCODE -ne 0) { Write-Warning 'Extras pack install failed (see above).' }
  }
}

# 2. Kickoff skill ------------------------------------------------------------
Write-Step 'Skill: project-kickoff'
$skillRepo = Join-Path $repo 'skills\project-kickoff'
New-Link (Join-Path $HermesHome 'skills\productivity\project-kickoff') $skillRepo
if ($ProjectsRoot -ne $DefaultRoot) {
  foreach ($f in 'SKILL.md', 'scripts\New-HermesProject.ps1') {
    $p = Join-Path $skillRepo $f
    $t = [IO.File]::ReadAllText($p)
    $t = $t.Replace($DefaultRoot, $ProjectsRoot).
            Replace($DefaultRoot.Replace('\', '\\'), $ProjectsRoot.Replace('\', '\\')).
            Replace($DefaultRoot.Replace('\', '/'), $ProjectsRoot.Replace('\', '/'))
    [IO.File]::WriteAllText($p, $t, (New-Object Text.UTF8Encoding($false)))
  }
  Write-Host "Projects folder set to $ProjectsRoot in the skill (git shows these 2 files as changed: keep them local)."
}

# 3. Researcher profile -------------------------------------------------------
Write-Step "Profile: $ResearcherProfile"
$profileDir = Join-Path $HermesHome "profiles\$ResearcherProfile"
if (Test-Path (Join-Path $profileDir 'config.yaml')) {
  Write-Host "Profile '$ResearcherProfile' exists: kept as is (its SOUL.md is refreshed by Deploy-HermesCustom.ps1)."
} else {
  & hermes profile install (Join-Path $repo 'profiles\researcher') --name $ResearcherProfile --yes
  if ($LASTEXITCODE -ne 0) { throw 'Researcher profile install failed (see above).' }
}
New-Link (Join-Path $profileDir 'skills\productivity\project-kickoff') $skillRepo

# 4. Settings -----------------------------------------------------------------
Write-Step "Settings for: $($SettingsProfiles -join ', ')"
$settings = Get-Content (Join-Path $repo 'settings\config-set.txt') | Where-Object { $_ -and $_ -notmatch '^\s*#' }
foreach ($prof in $SettingsProfiles) {
  $failed = 0
  foreach ($line in $settings) {
    $key, $value = $line.Trim() -split '\s+', 2
    & hermes -p $prof config set $key $value *> $null
    if ($LASTEXITCODE -ne 0) { $failed++; Write-Warning "[$prof] could not set $key" }
  }
  Write-Host "[$prof] $($settings.Count - $failed) of $($settings.Count) settings applied"
}

# 5. Desktop page copy and researcher instructions ------------------------------
Write-Step 'Deploy'
& (Join-Path $PSScriptRoot 'Deploy-HermesCustom.ps1') -ResearcherProfile $ResearcherProfile

Write-Step 'Done. Still to do by hand'
Write-Host @"
  1. Choose your models (keys are never part of this package):
       hermes model
       hermes -p $ResearcherProfile model
  2. Restart the gateway:  hermes gateway restart
  3. In the Hermes app: Settings > Plugins, turn on Projects Hub and SourceBook, then press Ctrl+R.
  4. Check: hermes skills list   (project-kickoff should show as enabled)
"@
