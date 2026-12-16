# Windows : pose le chemin stable ~\.local\share\agentkit (copie du dossier claude\) ; l'installeur Python fait le reste.
# Usage : powershell -File install.ps1
$ErrorActionPreference = "Stop"
$ici = Split-Path -Parent $MyInvocation.MyCommand.Path
$stable = Join-Path $HOME ".local\share\agentkit"
New-Item -ItemType Directory -Force -Path (Split-Path $stable) | Out-Null
if (Test-Path $stable) { Remove-Item -Recurse -Force $stable }
Copy-Item -Recurse -Force (Join-Path $ici "claude") $stable
Write-Host "agentkit posé dans $stable (copie : relance ce script après chaque mise à jour du dépôt)"
