$ErrorActionPreference = "Stop"
$packageRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$statePath = Join-Path $packageRoot ".runtime\processes.json"

if (-not (Test-Path -LiteralPath $statePath -PathType Leaf)) {
  Write-Host "No runtime state was found. No process will be stopped." -ForegroundColor Yellow
  exit 0
}

$state = Get-Content -LiteralPath $statePath -Raw -Encoding utf8 | ConvertFrom-Json
$allowedNames = @("python", "python3", "node")
$failed = $false

foreach ($entry in @(
  @{ Name = "Frontend"; Id = [int]$state.frontend_pid },
  @{ Name = "Backend"; Id = [int]$state.backend_pid }
)) {
  $process = Get-Process -Id $entry.Id -ErrorAction SilentlyContinue
  if (-not $process) {
    Write-Host "$($entry.Name) is already stopped."
    continue
  }
  if ($process.ProcessName -notin $allowedNames) {
    Write-Host "Refusing to stop PID $($entry.Id): process $($process.ProcessName) is not an expected Demo service." -ForegroundColor Red
    $failed = $true
    continue
  }
  Stop-Process -Id $entry.Id -Force
  Write-Host "Stopped $($entry.Name) (PID $($entry.Id))." -ForegroundColor Green
}

if (-not $failed) {
  Remove-Item -LiteralPath $statePath -Force
  exit 0
}
exit 1
