# Install the standalone Celery Man (Cinco Identity Generator 2.5) CLI + Agent Skill on Windows.
#   powershell -ExecutionPolicy Bypass -File .\install.ps1
#   powershell -ExecutionPolicy Bypass -File .\install.ps1 -SkillDir "C:\custom\skills"
param(
    [string[]]$SkillDir = @()
)
$ErrorActionPreference = "Stop"

$Src = Split-Path -Parent $MyInvocation.MyCommand.Path
$HomeDir = if ($env:CELERY_MAN_HOME) { $env:CELERY_MAN_HOME } else { Join-Path $env:USERPROFILE ".celery-man" }
$App = Join-Path $HomeDir "app"
$Bin = Join-Path $env:LOCALAPPDATA "celery-man\bin"

$Py = (Get-Command python -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty Source)
if (-not $Py) {
    throw "python not found on PATH. Install Python 3.9+ (e.g. winget install Python.Python.3.12) and retry."
}

Write-Host "-> installing app in $App"
New-Item -ItemType Directory -Force -Path (Join-Path $App "celery_man"), (Join-Path $HomeDir "cache"), $Bin | Out-Null
Copy-Item -Force (Join-Path $Src "celery_man\*.py") (Join-Path $App "celery_man\")

$CmdPath = Join-Path $Bin "celery-man.cmd"
@"
@echo off
setlocal
set PYTHONPATH=$App
"$Py" -m celery_man.cli %*
"@ | Set-Content -Path $CmdPath -Encoding ASCII
Write-Host "-> installed CLI $CmdPath"

$UserPath = [Environment]::GetEnvironmentVariable("Path", "User")
if (-not ($UserPath -split ";" | Where-Object { $_ -eq $Bin })) {
    [Environment]::SetEnvironmentVariable("Path", ($UserPath.TrimEnd(";") + ";" + $Bin), "User")
    Write-Host "-> added $Bin to user PATH (reopen terminal to use `celery-man`)"
}

$Installed = $false
foreach ($Root in @(
    (Join-Path $env:USERPROFILE ".agents\skills"),
    (Join-Path $env:USERPROFILE ".pi\agent\skills"),
    (Join-Path $env:USERPROFILE ".hermes\skills"),
    (Join-Path $env:USERPROFILE ".claude\skills"),
    (Join-Path $env:USERPROFILE ".codex\skills"),
    (Join-Path $env:USERPROFILE ".config\opencode\skills"),
    (Join-Path $env:USERPROFILE ".cursor\skills"),
    (Join-Path $env:USERPROFILE ".gemini\skills")
)) {
    if (Test-Path (Split-Path -Parent $Root)) {
        $Dest = Join-Path $Root "celery-man"
        New-Item -ItemType Directory -Force -Path $Dest | Out-Null
        Copy-Item -Force (Join-Path $Src "skills\celery-man\SKILL.md") (Join-Path $Dest "SKILL.md")
        Write-Host "-> skill installed: $Dest\SKILL.md"
        $Installed = $true
    }
}
foreach ($Root in $SkillDir) {
    if ($Root) {
        $Dest = Join-Path $Root "celery-man"
        New-Item -ItemType Directory -Force -Path $Dest | Out-Null
        Copy-Item -Force (Join-Path $Src "skills\celery-man\SKILL.md") (Join-Path $Dest "SKILL.md")
        Write-Host "-> skill installed: $Dest\SKILL.md"
        $Installed = $true
    }
}
if (-not $Installed) {
    $Dest = Join-Path $env:USERPROFILE ".agents\skills\celery-man"
    New-Item -ItemType Directory -Force -Path $Dest | Out-Null
    Copy-Item -Force (Join-Path $Src "skills\celery-man\SKILL.md") (Join-Path $Dest "SKILL.md")
    Write-Host "-> skill installed: $Dest\SKILL.md"
}

Write-Host "done. Try: celery-man --sequence celery-man"
