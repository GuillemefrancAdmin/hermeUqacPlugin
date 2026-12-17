<#
.SYNOPSIS
  Installs the hermeUqacPlugin setup on a PC that already has Hermes Agent:
  my customised plugins (full source in plugins\, e.g. Projects Hub) + SourceBook, the project-kickoff skill,
  the researcher profile, the DO/DA specialist profile, and the shared time-limit settings.

.DESCRIPTION
  Run from a clone of this repository, in a normal PowerShell window (not as admin):
    git clone <this repo> D:\Github\hermeUqacPlugin
    D:\Github\hermeUqacPlugin\scripts\Install-HermesCustom.ps1 -ProjectsRoot "D:\Github\hermesProject"

  Safe to run again: each step checks what is already in place.
  Hermes asks you to approve each plugin's permissions during the plugin step: that is expected.
  Never copies keys or passwords. Each user sets their own model afterwards (see the end of the run).

.PARAMETER ProjectsRoot   Folder where new projects are created. Asked if not given.
.PARAMETER WithExtras     Also install the optional display plugins (pack\hermes-pack-extras.yaml).
.PARAMETER SkipPlugins    Skip the plugin step (customised plugins in plugins\, SourceBook).
.PARAMETER SkipHubSkills  Skip reinstalling the hub skills listed in skills\hub-skills.txt.
.PARAMETER ResearcherProfile  Name of the researcher profile to install (default: researcher).
.PARAMETER SpecialistProfile  Name of the DO/DA specialist profile to install (default: specialistedo).
.PARAMETER SettingsProfiles   Profiles that get settings\config-set.txt (default: default + researcher).
#>
param(
  [string]   $ProjectsRoot,
  [switch]   $WithExtras,
  [switch]   $SkipPlugins,
  [switch]   $SkipHubSkills,
  [string]   $ResearcherProfile = 'researcher',
  [string]   $SpecialistProfile = 'specialistedo',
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
    $backup = "$path.before-hermeUqacPlugin-$(Get-Date -Format yyyyMMdd-HHmmss)"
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
  Write-Step 'Plugins'
  # Unmodified plugins come from their authors, pinned to exact versions.
  & hermes plugins pack install (Join-Path $repo 'pack\hermes-pack.yaml')
  if ($LASTEXITCODE -ne 0) { throw 'Plugin pack install failed (see above).' }

  # Customised plugins: their full source is in this repository (plugins\<name>).
  # Hermes runs them from here through a folder link and never updates them itself.
  foreach ($dir in Get-ChildItem (Join-Path $repo 'plugins') -Directory) {
    if (-not (Test-Path (Join-Path $dir.FullName 'plugin.yaml'))) { continue }
    New-Link (Join-Path $HermesHome "plugins\$($dir.Name)") $dir.FullName
    & hermes plugins enable $dir.Name
    if ($LASTEXITCODE -ne 0) { Write-Warning "Could not enable $($dir.Name) (see above)." }
  }
  if ($WithExtras) {
    & hermes plugins pack install (Join-Path $repo 'pack\hermes-pack-extras.yaml')
    if ($LASTEXITCODE -ne 0) { Write-Warning 'Extras pack install failed (see above).' }
  }
}

# 2. Own skills (linked) --------------------------------------------------------
Write-Step 'Skills: project-kickoff, idea-workflow'
$skillRepo = Join-Path $repo 'skills\project-kickoff'
$ideaRepo  = Join-Path $repo 'skills\idea-workflow'
New-Link (Join-Path $HermesHome 'skills\productivity\project-kickoff') $skillRepo
New-Link (Join-Path $HermesHome 'skills\idea-workflow') $ideaRepo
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
New-Link (Join-Path $profileDir 'skills\idea-workflow') $ideaRepo

# 3a. DO/DA specialist profile ------------------------------------------------
Write-Step "Profile: $SpecialistProfile"
$specDir = Join-Path $HermesHome "profiles\$SpecialistProfile"
if (Test-Path (Join-Path $specDir 'config.yaml')) {
  Write-Host "Profile '$SpecialistProfile' exists: kept as is (its SOUL.md is refreshed by Deploy-HermesCustom.ps1)."
} else {
  & hermes profile install (Join-Path $repo 'profiles\specialistedo') --name $SpecialistProfile --yes
  if ($LASTEXITCODE -ne 0) { throw 'Specialist profile install failed (see above).' }
}
New-Link (Join-Path $specDir 'skills\productivity\redaction-do-da') (Join-Path $repo 'skills\redaction-do-da')
New-Link (Join-Path $specDir 'skills\productivity\project-kickoff') $skillRepo
# SourceBook: the specialist reads the default profile's notebooks (one folder link; a link per notebook is refused).
$specNotebooks = Join-Path $specDir 'plugin-data\sourcebook\notebooks'
$defNotebooks  = Join-Path $HermesHome 'plugin-data\sourcebook\notebooks'
if (-not (Test-Path $specNotebooks)) {
  New-Item -ItemType Directory -Force -Path $defNotebooks | Out-Null
  New-Link $specNotebooks $defNotebooks
} else { Write-Host "kept            $specNotebooks" }
$kb = Join-Path $ProjectsRoot 'agentSpecialisteDo'
if (-not (Test-Path (Join-Path $kb 'gabarits'))) {
  Write-Warning "Knowledge base not found: copy the agentSpecialisteDo project folder (gabarits\, baseConnaissance\, ...) to $kb. It is not in this repository."
}

# 3b. Hub skills (reinstalled by identifier from skills\hub-skills.txt) -----------
if ($SkipHubSkills) {
  Write-Host "`nHub skills skipped (-SkipHubSkills)."
} else {
  Write-Step 'Hub skills'
  $hub = Get-Content (Join-Path $repo 'skills\hub-skills.txt') | Where-Object { $_ -and $_ -notmatch '^\s*#' }
  foreach ($line in $hub) {
    $id, $profs = $line.Trim() -split '\s+', 2
    foreach ($prof in ($profs -split ',')) {
      $target = if ($prof -eq 'researcher') { $ResearcherProfile } else { $prof }
      $skillsDir = if ($target -eq 'default') { Join-Path $HermesHome 'skills' } else { Join-Path $HermesHome "profiles\$target\skills" }
      $lock = Join-Path $skillsDir '.hub\lock.json'
      $installed = $false
      if (Test-Path $lock) {
        $entries = (Get-Content $lock -Raw | ConvertFrom-Json).installed
        if ($entries) { $installed = @($entries.PSObject.Properties | Where-Object { $_.Value.identifier -eq $id }).Count -gt 0 }
      }
      if ($installed) { Write-Host "already installed  [$target] $id"; continue }
      & hermes -p $target skills install $id --yes
      if ($LASTEXITCODE -ne 0) { Write-Warning "[$target] could not install $id (see above)." }
    }
  }
}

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

# 4b. Bundled skills on a new profile -------------------------------------------
# Hermes copies its bundled skills into a profile only when the profile first starts.
# Seed them now, so the deploy below can put the modified grounded-citations in place.
# A profile that opted out of bundled skills (.no-bundled-skills) is left alone.
Write-Step 'Bundled skills'
foreach ($prof in @('default', $ResearcherProfile, $SpecialistProfile)) {
  $home_ = if ($prof -eq 'default') { $HermesHome } else { Join-Path $HermesHome "profiles\$prof" }
  if (Test-Path (Join-Path $home_ 'skills\research\grounded-citations\SKILL.md')) { Write-Host "already seeded  [$prof]"; continue }
  if (Test-Path (Join-Path $home_ '.no-bundled-skills')) { Write-Host "opted out       [$prof] (bundled skills not seeded)"; continue }
  & hermes -p $prof skills opt-in --sync
  if ($LASTEXITCODE -ne 0) { Write-Warning "[$prof] could not seed the bundled skills (see above)." }
}

# 5. Desktop page copy and researcher instructions ------------------------------
Write-Step 'Deploy'
& (Join-Path $PSScriptRoot 'Deploy-HermesCustom.ps1') -ResearcherProfile $ResearcherProfile -SpecialistProfile $SpecialistProfile

# 6. Answers watch of the specialist (cron job, monitor mode) ---------------------
Write-Step 'Answers watch (cron job surveiller-reponses-do)'
$specScripts = Join-Path $specDir 'scripts'
if (Test-Path $specScripts) {
  # Projects folder read by the monitor script (UTF-8 without BOM).
  [IO.File]::WriteAllText((Join-Path $specScripts 'surveillerReponses.cfg'), $ProjectsRoot, (New-Object Text.UTF8Encoding $false))
  $jobs = (& hermes -p $SpecialistProfile cron list --all 2>&1) -join "`n"
  if ($jobs -match 'surveiller-reponses-do') {
    Write-Host 'Job surveiller-reponses-do exists: kept as is.'
  } else {
    $prompt = [IO.File]::ReadAllText((Join-Path $repo 'skills\redaction-do-da\references\promptSurveillance.txt'), [Text.Encoding]::UTF8)
    & hermes -p $SpecialistProfile cron create 'every 30m' $prompt --name surveiller-reponses-do `
      --monitor-script surveillerReponses.py --skill redaction-do-da --deliver local --catch-up on
    if ($LASTEXITCODE -ne 0) { Write-Warning 'Could not create the answers watch job (see above).' }
  }
} else { Write-Warning "No scripts folder in profile ${SpecialistProfile}: answers watch not created." }

Write-Step 'Done. Still to do by hand'
Write-Host @"
  1. Choose your models (keys are never part of this package):
       hermes model
       hermes -p $ResearcherProfile model
       hermes -p $SpecialistProfile model
  2. Restart the gateway:  hermes gateway restart
  3. In the Hermes app: Settings > Plugins, turn on Projects Hub and SourceBook, then press Ctrl+R.
  4. Check: hermes skills list   (project-kickoff and the idea-* skills should show as enabled)
     Check: hermes -p $SpecialistProfile skills list   (redaction-do-da should show as enabled)
  5. Check: hermes skills list-modified   (grounded-citations should be listed)
"@
