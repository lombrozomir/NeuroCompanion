# Start local companion bridge (:8766) + reverse tunnel to VPS.
# Requires: NEURO_VPS_PASS in env (or SSH key configured later)

$ErrorActionPreference = "Stop"
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
# NeuroCompanion/scripts -> NeuroCompanion -> NEUROLOCAL
$neurolocal = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
if (-not (Test-Path "$neurolocal\Launcher\server.py")) {
  $neurolocal = "E:\NEUROLOCAL"
}

$py = "$neurolocal\Launcher\.venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }

Write-Host "Starting bridge on 127.0.0.1:8766"
Start-Process -FilePath $py -ArgumentList "_run_bridge_8766.py" -WorkingDirectory "$neurolocal\Launcher" -WindowStyle Minimized

Start-Sleep -Seconds 2
if (-not $env:NEURO_VPS_PASS) {
  Write-Host "Set NEURO_VPS_PASS then re-run for tunnel, or use SSH key with start-tunnel.ps1"
  exit 0
}

$env:NEURO_TUNNEL_LOCAL_PORT = "8766"
$env:NEURO_VPS_HOST = $(if ($env:NEURO_VPS_HOST) { $env:NEURO_VPS_HOST } else { "150.241.70.83" })
Write-Host "Starting tunnel to $($env:NEURO_VPS_HOST)"
Start-Process -FilePath "python" -ArgumentList "$PSScriptRoot\tunnel_to_vps.py" -WindowStyle Minimized
Write-Host "Open phone: http://$($env:NEURO_VPS_HOST):8787/"
Write-Host "Token file: $neurolocal\Launcher\companion_token.txt"
