<#
  Builds my own Hermes desktop app (sideload MSIX) from hermes-agent/ in this repository.

  Steps (each one can be run alone):
    -Sync     Copy hermes-agent/ (with its history and my local patches) into the build checkout
              C:\hsb: `git subtree split` to the branch hermes-build, then C:\hsb is set to it.
              C:\hsb is a build folder only: never edit there, edit hermes-agent/ and sync.
    -Cert     Create my code-signing certificate once (CurrentUser\My, subject $Publisher) and
              export its public part to $OutDir\hermeUqacPlugin-signing.cer. No admin needed.
    -Build    Run Hermes's own scripts\build-bundle.ps1 in C:\hsb with HERMES_MSIX_PUBLISHER set,
              so the package carries my publisher (a separate app beside the official Hermes).
    -Sign     Sign the built .msix files with my certificate (signtool from the Windows SDK).
  With no switch: -Sync -Cert.

  Installing the signed package needs the certificate trusted once, from an ADMIN PowerShell:
    Import-Certificate -FilePath "$env:LOCALAPPDATA\hermes-build\hermeUqacPlugin-signing.cer" -CertStoreLocation Cert:\LocalMachine\TrustedPeople
  then: Add-AppxPackage <path to the .msix>

  Usage:  .\scripts\Build-HermesDesktop.ps1 [-Sync] [-Cert] [-Build] [-Sign]
#>
param(
  [switch] $Sync,
  [switch] $Cert,
  [switch] $Build,
  [switch] $Sign,
  [string] $BuildDir = 'C:\hsb',
  [string] $Publisher = 'CN=hermeUqacPlugin',
  [string] $OutDir = (Join-Path $env:LOCALAPPDATA 'hermes-build')
)
$ErrorActionPreference = 'Stop'
if (-not ($Sync -or $Cert -or $Build -or $Sign)) { $Sync = $true; $Cert = $true }
$repo = Split-Path $PSScriptRoot -Parent

function Invoke-Git {
  & git @args
  if ($LASTEXITCODE) { throw "git $($args -join ' ') failed (exit $LASTEXITCODE)" }
}

function Get-SigningCert {
  Get-ChildItem Cert:\CurrentUser\My -CodeSigningCert |
    Where-Object { $_.Subject -eq $Publisher -and $_.NotAfter -gt (Get-Date) } |
    Sort-Object NotAfter -Descending | Select-Object -First 1
}

if ($Sync) {
  Write-Host "sync: splitting hermes-agent/ into branch hermes-build"
  Push-Location $repo
  try { Invoke-Git subtree split --prefix=hermes-agent -b hermes-build -q } finally { Pop-Location }
  if (-not (Test-Path (Join-Path $BuildDir '.git'))) {
    Invoke-Git clone --single-branch --branch hermes-build $repo $BuildDir
  } else {
    $dirty = & git -C $BuildDir status --porcelain --untracked-files=no
    if ($dirty) { throw "$BuildDir has edited files. Edit hermes-agent/ in $repo instead; clean $BuildDir first." }
    Invoke-Git -C $BuildDir fetch -q origin '+hermes-build:refs/remotes/origin/hermes-build'
    Invoke-Git -C $BuildDir checkout -q -B hermes-build origin/hermes-build
  }
  Write-Host "sync: $BuildDir at $(& git -C $BuildDir log -1 --format='%h %s')"
}

if ($Cert) {
  $c = Get-SigningCert
  if (-not $c) {
    Write-Host "cert: creating code-signing certificate $Publisher (CurrentUser\My, 3 years)"
    $c = New-SelfSignedCertificate -Type CodeSigningCert -Subject $Publisher -CertStoreLocation Cert:\CurrentUser\My `
      -KeyUsage DigitalSignature -FriendlyName 'hermeUqacPlugin MSIX signing' -NotAfter (Get-Date).AddYears(3) `
      -TextExtension @('2.5.29.19={text}')
  }
  New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
  $cer = Join-Path $OutDir 'hermeUqacPlugin-signing.cer'
  Export-Certificate -Cert $c -FilePath $cer | Out-Null
  $trusted = Get-ChildItem Cert:\LocalMachine\TrustedPeople | Where-Object { $_.Thumbprint -eq $c.Thumbprint }
  Write-Host "cert: $($c.Subject)  thumbprint $($c.Thumbprint)  valid to $($c.NotAfter.ToString('yyyy-MM-dd'))"
  Write-Host "cert: public part exported to $cer"
  if (-not $trusted) {
    Write-Host "cert: not trusted yet. Once, in an ADMIN PowerShell:"
    Write-Host "      Import-Certificate -FilePath `"$cer`" -CertStoreLocation Cert:\LocalMachine\TrustedPeople"
  }
}

if ($Build) {
  $env:HERMES_MSIX_PUBLISHER = $Publisher
  try {
    & (Join-Path $BuildDir 'scripts\build-bundle.ps1')
    if ($LASTEXITCODE) { throw "build-bundle.ps1 failed (exit $LASTEXITCODE)" }
  } finally {
    Remove-Item Env:HERMES_MSIX_PUBLISHER -ErrorAction SilentlyContinue
  }
}

if ($Sign) {
  $c = Get-SigningCert
  if (-not $c) { throw "No certificate ${Publisher}: run with -Cert first." }
  $signtool = Get-ChildItem 'C:\Program Files (x86)\Windows Kits\10\bin\*\x64\signtool.exe' -ErrorAction SilentlyContinue |
    Sort-Object FullName -Descending | Select-Object -First 1
  if (-not $signtool) { throw 'signtool.exe not found: install the Windows SDK.' }
  $packages = @(Get-ChildItem (Join-Path $BuildDir 'apps\desktop\release') -Include '*.msix', '*.msixbundle' -Recurse)
  if (-not $packages) { throw "No .msix in $BuildDir\apps\desktop\release: run with -Build first." }
  foreach ($p in $packages) {
    & $signtool.FullName sign /fd SHA256 /sha1 $c.Thumbprint /s My $p.FullName
    if ($LASTEXITCODE) { throw "signtool failed on $($p.Name)" }
    Write-Host "signed: $($p.FullName)"
  }
}
