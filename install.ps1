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
New-Item -ItemType Directory -Force -Path (Join-Path $App "scripts"), (Join-Path $HomeDir "cache"), $Bin | Out-Null
Copy-Item -Force (Join-Path $Src "skills\celery-man\scripts\*.py") (Join-Path $App "scripts\")

$CmdPath = Join-Path $Bin "celery-man.cmd"
@"
@echo off
setlocal
"$Py" "$App\scripts\celery_man.py" %*
"@ | Set-Content -Path $CmdPath -Encoding ASCII
Write-Host "-> installed CLI $CmdPath"

$UserPath = [Environment]::GetEnvironmentVariable("Path", "User")
if (-not ($UserPath -split ";" | Where-Object { $_ -eq $Bin })) {
    [Environment]::SetEnvironmentVariable("Path", ($UserPath.TrimEnd(";") + ";" + $Bin), "User")
    Write-Host "-> added $Bin to user PATH (reopen terminal to use `celery-man`)"
}

function Install-SkillTo($Root) {
    $Dest = Join-Path $Root "celery-man"
    New-Item -ItemType Directory -Force -Path (Join-Path $Dest "scripts") | Out-Null
    Copy-Item -Force (Join-Path $Src "skills\celery-man\SKILL.md") (Join-Path $Dest "SKILL.md")
    Copy-Item -Force (Join-Path $Src "skills\celery-man\scripts\*.py") (Join-Path $Dest "scripts\")
    Write-Host "-> skill installed: $Dest\"
}

# Always install into universal ~/.agents/skills/ (read by 50+ harnesses) + every detected harness dir
Install-SkillTo (Join-Path $env:USERPROFILE ".agents\skills")

$Targets = @(
    @(".gemini", ".gemini\config\skills"),
    @(".gemini", ".gemini\skills"),
    @(".pi", ".pi\agent\skills"),
    @(".hermes", ".hermes\skills"),
    @(".claude", ".claude\skills"),
    @(".codex", ".codex\skills"),
    @(".config\opencode", ".config\opencode\skills"),
    @(".config\agents", ".config\agents\skills"),
    @(".config\goose", ".config\goose\skills"),
    @(".cursor", ".cursor\skills"),
    @(".copilot", ".copilot\skills"),
    @(".codeium\windsurf", ".codeium\windsurf\skills"),
    @(".cline", ".cline\skills"),
    @(".roo", ".roo\skills"),
    @(".openclaw", ".openclaw\skills"),
    @(".factory", ".factory\skills")
)
foreach ($Pair in $Targets) {
    if (Test-Path (Join-Path $env:USERPROFILE $Pair[0])) {
        Install-SkillTo (Join-Path $env:USERPROFILE $Pair[1])
    }
}
foreach ($Root in $SkillDir) {
    if ($Root) {
        Install-SkillTo $Root
    }
}

Write-Host "done. Try: celery-man --sequence celery-man"
