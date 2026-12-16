<#
.SYNOPSIS
  Create a Hermes project from the terminal: folder + SourceBook notebook + Kanban board (one per project)
  + AGENTS.md (kickoff and task rules) + `hermes project create`, and optionally the analysis card.

.EXAMPLE
  & "$env:LOCALAPPDATA\hermes\skills\productivity\project-kickoff\scripts\New-HermesProject.ps1" `
    -Name "Batterie Edison" `
    -Subject "Batteries nickel-fer pour stockage solaire domestique" -Goal "Décider si c'est viable"
#>
param(
  [Parameter(Mandatory)] [string] $Name,
  [string] $Folder,   # default: D:\Github\hermesProject\<nameInCamelCase>
  [string] $Subject = "(à préciser)",
  [string] $Goal = "(à préciser)",
  [ValidateSet('UQAC', 'Personnel', '')] [string] $Type = '',   # project type asked by the kickoff
  [string] $Cadrage,     # the kickoff's Cadrage (grill-me synthesis); empty = "Aucun cadrage"
  [switch] $NoAnalysis   # by default the "Analyse approfondie" card is created and runs in the background
)
$ErrorActionPreference = 'Stop'
$template = Join-Path $PSScriptRoot '..\templates\AGENTS.md'

# Slug shared by the project and its board: lowercase ASCII, words joined by '-'
$plain = -join ($Name.Normalize([Text.NormalizationForm]::FormD).ToCharArray() |
  ? { [Globalization.CharUnicodeInfo]::GetUnicodeCategory($_) -ne 'NonSpacingMark' })
$plain = $plain -creplace '([a-z0-9])([A-Z])', '$1 $2'   # keep word breaks of "LimaWorkflow"
$slug = ($plain.ToLower() -replace '[^a-z0-9]+', '-').Trim('-')
if (-not $slug) { throw "Cannot make a slug from '$Name'" }
# Folder name in camelCase: "Batterie Edison" -> batterieEdison
$words = $slug -split '-'
$folderName = $words[0] + -join ($words | Select -Skip 1 | % { $_.Substring(0,1).ToUpper() + $_.Substring(1) })
if (-not $Folder) { $Folder = Join-Path 'D:\Github\hermesProject' $folderName }
Write-Host "Folder: $Folder"

New-Item -ItemType Directory -Force -Path $Folder | Out-Null

# 1. SourceBook notebook (reused if one with this title exists)
$env:HERMES_HOME = if ($env:HERMES_HOME) { $env:HERMES_HOME } else { Join-Path $env:LOCALAPPDATA 'hermes' }
$nbJson = python -I (Join-Path $PSScriptRoot 'new_notebook.py') $Name 2>&1 | Out-String
try { $notebook = ($nbJson | ConvertFrom-Json).id } catch { $notebook = $null }
if ($notebook) { Write-Host "SourceBook notebook: $notebook" } else { Write-Warning "SourceBook notebook not created: $nbJson"; $notebook = '(aucun)' }

# 2. Kanban board of the project
$boards = hermes kanban boards list 2>&1 | Out-String
if ($boards -match "(?m)^\W*$([regex]::Escape($slug))\s") { Write-Host "Kanban board '$slug' already exists." }
else { hermes kanban boards create $slug --name $Name --default-workdir $Folder 2>&1 | Out-String | Write-Host }

# 3. AGENTS.md
$agents = Join-Path $Folder 'AGENTS.md'
if (Test-Path $agents) {
  Write-Host "AGENTS.md already exists in $Folder - left as is."
} else {
  $text = (Get-Content $template -Raw -Encoding UTF8).
    Replace('{{PROJECT_NAME}}', $Name).Replace('{{SUBJECT}}', $Subject).Replace('{{GOAL}}', $Goal).
    Replace('{{FOLDER}}', $Folder).Replace('{{DATE}}', (Get-Date -Format 'yyyy-MM-dd')).
    Replace('{{NOTEBOOK_ID}}', $notebook).Replace('{{BOARD}}', $slug).
    Replace('{{PROJECT_TYPE}}', $(if ($Type) { $Type } else { 'non précisé' })).
    Replace('{{CADRAGE}}', $(if ($Cadrage) { $Cadrage } else { 'Aucun cadrage' }))
  [IO.File]::WriteAllText($agents, $text, (New-Object Text.UTF8Encoding $false))
  Write-Host "Wrote $agents"
}

# 4. The project itself, bound to its board
hermes project create $Name $Folder --slug $slug --board $slug --use 2>&1 | Out-String | Write-Host

# Make sure the folder is attached as the primary folder (the project page reads it from there).
$show = hermes project show $slug 2>&1 | Out-String
if ($show -notmatch [regex]::Escape("primary: $Folder")) {
  Write-Host "Folder not attached yet: adding it as primary."
  hermes project add-folder $slug $Folder --primary 2>&1 | Out-String | Write-Host
  $show = hermes project show $slug 2>&1 | Out-String
  if ($show -notmatch [regex]::Escape("primary: $Folder")) { throw "Project $slug still has no primary folder ($Folder)." }
}

# 5. The analysis card, delegated to a background worker (ready -> picked up within a minute)
if (-not $NoAnalysis) {
  python -I (Join-Path $PSScriptRoot 'delegate_analysis.py') --slug $slug --folder $Folder --notebook $notebook `
    --name $Name --subject $Subject --goal $Goal $(if ($Cadrage) { '--brief'; ($Cadrage -replace '\s+', ' ') } elseif ($Type) { '--brief'; "Type : $Type" }) 2>&1 | Out-String | Write-Host
}
Write-Host "Done. Project '$Name' (slug $slug): sidebar of the Hermes desktop app; its tasks are on the Kanban board '$slug'."
