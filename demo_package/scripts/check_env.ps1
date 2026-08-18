param(
  [switch]$AllowOccupiedPorts
)

$ErrorActionPreference = "Stop"
$packageRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$projectRoot = (Resolve-Path (Join-Path $packageRoot "..")).Path
$script:failed = $false

function Show-Check([string]$Name, [bool]$Passed, [string]$Detail) {
  $state = if ($Passed) { " OK " } else { "FAIL" }
  $color = if ($Passed) { "Green" } else { "Red" }
  Write-Host "[$state] $Name - $Detail" -ForegroundColor $color
  if (-not $Passed) { $script:failed = $true }
}

function Find-Python {
  $venvPython = Join-Path $projectRoot "backend\.venv\Scripts\python.exe"
  if (Test-Path -LiteralPath $venvPython -PathType Leaf) { return $venvPython }
  $python = Get-Command python.exe -ErrorAction SilentlyContinue
  if ($python) { return $python.Source }
  $py = Get-Command py.exe -ErrorAction SilentlyContinue
  if ($py) { return $py.Source }
  return $null
}

$python = Find-Python
Show-Check "Python" ([bool]$python) $(if ($python) { "available" } else { "Python 3 not found" })

$node = Get-Command node.exe -ErrorAction SilentlyContinue
Show-Check "Node.js" ([bool]$node) $(if ($node) { (& $node.Source --version) } else { "node.exe not found" })

$npm = Get-Command npm.cmd -ErrorAction SilentlyContinue
Show-Check "npm" ([bool]$npm) $(if ($npm) { (& $npm.Source --version) } else { "npm.cmd not found" })

$backendReady = $false
if ($python) {
  & $python -c "import fastapi, uvicorn, pydantic, multipart, pandas, sklearn, openpyxl, yaml" 2>$null
  $backendReady = $LASTEXITCODE -eq 0
}
Show-Check "Backend dependencies" $backendReady $(if ($backendReady) { "core packages import successfully" } else { "install backend/requirements.txt" })

$frontendModules = Test-Path -LiteralPath (Join-Path $projectRoot "frontend\node_modules") -PathType Container
Show-Check "Frontend dependencies" $frontendModules $(if ($frontendModules) { "node_modules exists" } else { "run npm install in frontend" })

foreach ($port in @(8011, 5176)) {
  $listener = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
  $free = -not [bool]$listener
  if ($AllowOccupiedPorts -and -not $free) {
    Write-Host "[WARN] Port $port is occupied. No process will be stopped." -ForegroundColor Yellow
  } else {
    Show-Check "Port $port" $free $(if ($free) { "available" } else { "occupied; identify and stop the listener first" })
  }
}

$workspace = Test-Path -LiteralPath (Join-Path $projectRoot "backend\workspace") -PathType Container
Show-Check "Workspace" $workspace $(if ($workspace) { "backend/workspace exists" } else { "backend/workspace missing" })

$classification = Test-Path -LiteralPath (Join-Path $packageRoot "demo_data\uat_imbalanced_classification.csv") -PathType Leaf
$regression = Test-Path -LiteralPath (Join-Path $packageRoot "demo_data\uat_regression.csv") -PathType Leaf
Show-Check "Demo data" ($classification -and $regression) $(if ($classification -and $regression) { "classification and regression CSV files exist" } else { "minimum Demo CSV files missing" })

Write-Host ""
Write-Host "This check does not read or print .env, API keys, or tokens."
if ($script:failed) { exit 1 }
exit 0
