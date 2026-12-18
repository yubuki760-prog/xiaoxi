# Grouped one-click launcher for the code quality scanner.
# Usage:
#   powershell -ExecutionPolicy Bypass -File tools\scan_scripts\scan.ps1
#   powershell -ExecutionPolicy Bypass -File tools\scan_scripts\scan.ps1 -Groups static security
#   powershell -ExecutionPolicy Bypass -File tools\scan_scripts\scan.ps1 -BaselineCheck
param(
    [string[]]$Groups,
    [switch]$BaselineCheck,
    [switch]$UpdateBaseline,
    [switch]$ListGroups
)

$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $root

$py = ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = ".runtime\python311_full\python.exe" }
if (-not (Test-Path $py)) { $py = "python" }

$argsList = @("tools\code_quality_scan.py")
if ($ListGroups)      { $argsList += "--list-groups" }
if ($Groups)          { $argsList += "--groups"; $argsList += $Groups }
if ($BaselineCheck)   { $argsList += "--baseline-check" }
if ($UpdateBaseline)  { $argsList += "--update-baseline" }

& $py @argsList
exit $LASTEXITCODE
