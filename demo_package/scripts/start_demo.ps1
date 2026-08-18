param(
  [ValidateSet("development", "dev", "production", "prod")]
  [string]$Mode = "development"
)

$ErrorActionPreference = "Stop"
$packageRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$projectRoot = (Resolve-Path (Join-Path $packageRoot "..")).Path
$backendDir = Join-Path $projectRoot "backend"
$frontendDir = Join-Path $projectRoot "frontend"
$logsDir = Join-Path $packageRoot "logs"
$runtimeDir = Join-Path $packageRoot ".runtime"
$statePath = Join-Path $runtimeDir "processes.json"
$normalizedMode = if ($Mode -in @("production", "prod")) { "production" } else { "development" }

New-Item -ItemType Directory -Path $logsDir -Force | Out-Null
New-Item -ItemType Directory -Path $runtimeDir -Force | Out-Null

if (Test-Path -LiteralPath $statePath) {
  throw "A previous runtime state exists. Run stop_demo.bat first."
}

& (Join-Path $PSScriptRoot "check_env.ps1")
if ($LASTEXITCODE -ne 0) { throw "Environment check failed. No service was started." }

$python = Join-Path $backendDir ".venv\Scripts\python.exe"
$pythonPrefix = @()
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
  $pythonCommand = Get-Command python.exe -ErrorAction SilentlyContinue
  if ($pythonCommand) {
    $python = $pythonCommand.Source
  } else {
    $pyCommand = Get-Command py.exe -ErrorAction SilentlyContinue
    if (-not $pyCommand) { throw "Python is unavailable." }
    $python = $pyCommand.Source
    $pythonPrefix = @("-3")
  }
}

$started = @()
function Stop-StartedProcesses {
  foreach ($item in $started) {
    $process = Get-Process -Id $item.Id -ErrorAction SilentlyContinue
    if ($process) { Stop-Process -Id $item.Id -Force -ErrorAction SilentlyContinue }
  }
  foreach ($port in @(8011, 5176)) {
    $listener = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($listener) {
      $process = Get-Process -Id $listener.OwningProcess -ErrorAction SilentlyContinue
      if ($process -and $process.ProcessName -in @("python", "python3", "node")) {
        Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
      }
    }
  }
}

function Wait-Url([string]$Url, [int]$TimeoutSeconds = 60) {
  $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
  while ((Get-Date) -lt $deadline) {
    try {
      $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3
      if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 300) { return $true }
    } catch {
      Start-Sleep -Milliseconds 700
    }
  }
  return $false
}

try {
  Write-Host "[1/4] Starting Backend: http://127.0.0.1:8011" -ForegroundColor Cyan
  $backendOut = Join-Path $logsDir "backend.out.log"
  $backendErr = Join-Path $logsDir "backend.err.log"
  $backendArguments = $pythonPrefix + @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8011")
  $backend = Start-Process -FilePath $python -ArgumentList $backendArguments -WorkingDirectory $backendDir -RedirectStandardOutput $backendOut -RedirectStandardError $backendErr -WindowStyle Hidden -PassThru
  $started += $backend
  if (-not (Wait-Url "http://127.0.0.1:8011/health" 60)) {
    throw "Backend was not ready within 60 seconds. See logs/backend.err.log."
  }

  if ($normalizedMode -eq "production") {
    Write-Host "[2/4] Building production Frontend" -ForegroundColor Cyan
    $build = Start-Process -FilePath "npm.cmd" -ArgumentList @("run", "build") -WorkingDirectory $frontendDir -Wait -NoNewWindow -PassThru
    if ($build.ExitCode -ne 0) { throw "Frontend build failed." }

    Write-Host "[3/4] Starting production web server: http://127.0.0.1:5176" -ForegroundColor Cyan
    $frontend = Start-Process -FilePath "node.exe" -ArgumentList @((Join-Path $PSScriptRoot "demo_server.mjs")) -WorkingDirectory $projectRoot -RedirectStandardOutput (Join-Path $logsDir "frontend.out.log") -RedirectStandardError (Join-Path $logsDir "frontend.err.log") -WindowStyle Hidden -PassThru
  } else {
    Write-Host "[2/4] Using development build" -ForegroundColor Cyan
    Write-Host "[3/4] Starting Frontend: http://127.0.0.1:5176" -ForegroundColor Cyan
    $env:AUTOLAB_API_TARGET = "http://127.0.0.1:8011"
    $frontend = Start-Process -FilePath "cmd.exe" -ArgumentList @("/d", "/s", "/c", "npm.cmd run dev -- --host 127.0.0.1 --port 5176") -WorkingDirectory $frontendDir -RedirectStandardOutput (Join-Path $logsDir "frontend.out.log") -RedirectStandardError (Join-Path $logsDir "frontend.err.log") -WindowStyle Hidden -PassThru
  }
  $started += $frontend

  if (-not (Wait-Url "http://127.0.0.1:5176/" 60)) {
    throw "Frontend was not ready within 60 seconds. See logs/frontend.err.log."
  }

  $backendListener = Get-NetTCPConnection -LocalPort 8011 -State Listen | Select-Object -First 1
  $frontendListener = Get-NetTCPConnection -LocalPort 5176 -State Listen | Select-Object -First 1
  $state = @{
    mode = $normalizedMode
    started_at = (Get-Date).ToString("o")
    backend_pid = $backendListener.OwningProcess
    frontend_pid = $frontendListener.OwningProcess
    url = "http://127.0.0.1:5176/"
  }
  $state | ConvertTo-Json | Set-Content -LiteralPath $statePath -Encoding utf8

  Write-Host "[4/4] Opening browser" -ForegroundColor Cyan
  Start-Process "http://127.0.0.1:5176/"
  Write-Host ""
  Write-Host "AutoLab Demo is ready. Use stop_demo.bat to stop it." -ForegroundColor Green
  exit 0
} catch {
  Stop-StartedProcesses
  if (Test-Path -LiteralPath $statePath) { Remove-Item -LiteralPath $statePath -Force }
  Write-Host "[ERROR] $($_.Exception.Message)" -ForegroundColor Red
  exit 1
}
