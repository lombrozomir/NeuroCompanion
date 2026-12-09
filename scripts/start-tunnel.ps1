# Persistent reverse tunnel: home Launcher :8765 -> VPS 127.0.0.1:18765
# Usage:
#   $env:NEURO_VPS_HOST = "150.241.70.83"
#   $env:NEURO_VPS_USER = "root"
#   .\start-tunnel.ps1
#
# Prefer SSH key auth. Password auth works but is weaker.

$ErrorActionPreference = "Stop"
$hostName = $env:NEURO_VPS_HOST
if (-not $hostName) { $hostName = "150.241.70.83" }
$user = $env:NEURO_VPS_USER
if (-not $user) { $user = "root" }

$sshArgs = @(
  "-N",
  "-o", "ServerAliveInterval=30",
  "-o", "ServerAliveCountMax=3",
  "-o", "ExitOnForwardFailure=yes",
  "-R", "127.0.0.1:18765:127.0.0.1:8765",
  "$user@$hostName"
)

Write-Host "Tunneling local 8765 -> ${hostName}:18765 (loopback)"
Write-Host "Keep Launcher running. Ctrl+C stops tunnel."
while ($true) {
  try {
    & ssh @sshArgs
  } catch {
    Write-Host "ssh exited: $_"
  }
  Start-Sleep -Seconds 3
  Write-Host "reconnecting..."
}
