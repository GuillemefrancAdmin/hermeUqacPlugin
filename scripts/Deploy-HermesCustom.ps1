<#
  Copies the files Hermes cannot read through a folder link into the Hermes home.

  Linked already (no deploy needed):
    %LOCALAPPDATA%\hermes\skills\productivity\project-kickoff -> skills\project-kickoff
    %LOCALAPPDATA%\hermes\skills\idea-workflow               -> skills\idea-workflow (also in the researcher profile)
    %LOCALAPPDATA%\hermes\plugins\projects-hub               -> plugins\projects-hub
    %LOCALAPPDATA%\hermes\profiles\specialistedo\skills\productivity\redaction-do-da -> skills\redaction-do-da

  Copied by this script (single files, on another drive, so no link possible):
    profiles\default\SOUL.md    -> %LOCALAPPDATA%\hermes\SOUL.md (the main agent: delegates all work)
    profiles\researcher\SOUL.md -> %LOCALAPPDATA%\hermes\profiles\researcher\SOUL.md
    profiles\specialistedo\SOUL.md -> %LOCALAPPDATA%\hermes\profiles\specialistedo\SOUL.md (DO/DA specialist)
    skills\grounded-citations\** -> skills\research\grounded-citations\** (every file; default and researcher)
      (a skill shipped with Hermes and modified here: copied, not linked, so Hermes's bundled-skill sync
       keeps treating it as a user-modified copy, which it never updates, scripts included)
    skills\redaction-do-da\scripts\surveillerReponses.py -> profiles\specialistedo\scripts\surveillerReponses.py
      (monitor script of the cron job "surveiller-reponses-do": Hermes runs only scripts that are
       really inside the profile's scripts folder, so it cannot be a link)
    plugins\projects-hub\desktop\plugin.js -> %LOCALAPPDATA%\hermes\desktop-plugins\projects-hub\plugin.js
      (the desktop app reads its own copy; Hermes refreshes it at startup, this makes it immediate)

  The previous version of each copied file goes to %LOCALAPPDATA%\hermes\backups first.
  Usage:  .\scripts\Deploy-HermesCustom.ps1
#>
param([string] $ResearcherProfile = 'researcher', [string] $SpecialistProfile = 'specialistedo')
$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot -Parent
$hermes = if ($env:HERMES_HOME) { $env:HERMES_HOME }
          elseif (Test-Path (Join-Path $env:LOCALAPPDATA 'hermes')) { Join-Path $env:LOCALAPPDATA 'hermes' }
          else { Join-Path $HOME '.hermes' }
$stamp = Get-Date -Format yyyyMMdd-HHmmss
New-Item -ItemType Directory -Force -Path (Join-Path $hermes 'backups') | Out-Null

$copies = @(
  @{ From = 'profiles\default\SOUL.md'; To = 'SOUL.md'; Backup = 'default-SOUL.md' },
  @{ From = 'profiles\researcher\SOUL.md'; To = "profiles\$ResearcherProfile\SOUL.md"; Backup = "$ResearcherProfile-SOUL.md" },
  @{ From = 'profiles\specialistedo\SOUL.md'; To = "profiles\$SpecialistProfile\SOUL.md"; Backup = "$SpecialistProfile-SOUL.md" },
  @{ From = 'skills\redaction-do-da\scripts\surveillerReponses.py'; To = "profiles\$SpecialistProfile\scripts\surveillerReponses.py"; Backup = "$SpecialistProfile-scripts.surveillerReponses.py" },
  @{ From = 'plugins\projects-hub\desktop\plugin.js'; To = 'desktop-plugins\projects-hub\plugin.js'; Backup = 'desktop-plugins.projects-hub.plugin.js' }
)
# grounded-citations: every file of the skill (Hermes keeps a user-modified skill folder as-is, scripts included).
$gcRoot = Join-Path $repo 'skills\grounded-citations'
foreach ($target in @(@{ Dir = 'skills\research\grounded-citations'; Tag = 'default' },
                      @{ Dir = "profiles\$ResearcherProfile\skills\research\grounded-citations"; Tag = $ResearcherProfile })) {
  Get-ChildItem $gcRoot -Recurse -File | ForEach-Object {
    $rel = $_.FullName.Substring($gcRoot.Length + 1)
    $copies += @{ From = "skills\grounded-citations\$rel"; To = "$($target.Dir)\$rel"; Backup = "$($target.Tag)-grounded-citations.$($rel -replace '\\','.')" }
  }
}

# The specialist profile's scripts folder: created here when the profile exists (Hermes creates it only on first cron use).
$specHome = Join-Path $hermes "profiles\$SpecialistProfile"
if (Test-Path $specHome) { New-Item -ItemType Directory -Force -Path (Join-Path $specHome 'scripts') | Out-Null }

foreach ($c in $copies) {
  $src = Join-Path $repo $c.From
  $dst = Join-Path $hermes $c.To
  if (-not (Test-Path $src)) { Write-Warning "Missing in repo: $($c.From)"; continue }
  if (-not (Test-Path (Split-Path $dst -Parent))) { Write-Host "skipped    $($c.To) (Hermes creates that folder at its next start)"; continue }
  if ((Test-Path $dst) -and ((Get-FileHash $src).Hash -eq (Get-FileHash $dst).Hash)) {
    Write-Host "unchanged  $($c.To)"
    continue
  }
  if (Test-Path $dst) { Copy-Item $dst (Join-Path $hermes "backups\$($c.Backup).before-deploy-$stamp") }
  Copy-Item $src $dst -Force
  Write-Host "deployed   $($c.To)"
}
Write-Host "Done. Reload Hermes (Ctrl+R) for page changes; restart the gateway for plugin_api.py changes."
