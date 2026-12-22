# Windows: sets up the stable path ~\.local\share\agentkit (copy of the claude\ folder); the Python installer does the rest.
# Usage: powershell -File install.ps1
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$stable = Join-Path $HOME ".local\share\agentkit"
New-Item -ItemType Directory -Force -Path (Split-Path $stable) | Out-Null
if (Test-Path $stable) { Remove-Item -Recurse -Force $stable }
Copy-Item -Recurse -Force (Join-Path $here "claude") $stable
Write-Host "agentkit installed in $stable (a copy: run this script again after each repository update)"
