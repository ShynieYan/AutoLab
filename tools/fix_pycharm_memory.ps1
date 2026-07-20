param()

$ErrorActionPreference = "Stop"

$running = Get-Process pycharm64 -ErrorAction SilentlyContinue
if ($running) {
    Write-Host "PyCharm is still running. Please close PyCharm first, then rerun this script." -ForegroundColor Yellow
    exit 1
}

$projectRoot = Split-Path -Parent $PSScriptRoot
$ideaDir = Join-Path $projectRoot ".idea"
$sdkName = "Python 3.9 (AutoLab backend .venv)"
$sdkPython = Join-Path $projectRoot "backend\.venv\Scripts\python.exe"

if (-not (Test-Path $sdkPython)) {
    Write-Host "Project backend venv python not found: $sdkPython" -ForegroundColor Red
    exit 1
}

Set-Content -Path (Join-Path $ideaDir ".name") -Value "AutoLab" -Encoding UTF8

$miscPath = Join-Path $ideaDir "misc.xml"
$misc = @"
<?xml version="1.0" encoding="UTF-8"?>
<project version="4">
  <component name="ProjectRootManager" version="2" project-jdk-name="$sdkName" project-jdk-type="Python SDK" />
</project>
"@
Set-Content -Path $miscPath -Value $misc -Encoding UTF8

$imlPath = Join-Path $ideaDir "AutoLab.iml"
$iml = @"
<?xml version="1.0" encoding="UTF-8"?>
<module type="PYTHON_MODULE" version="4">
  <component name="NewModuleRootManager">
    <content url="file://`$MODULE_DIR`$">
      <excludeFolder url="file://`$MODULE_DIR`$/frontend/node_modules" />
      <excludeFolder url="file://`$MODULE_DIR`$/frontend/dist" />
      <excludeFolder url="file://`$MODULE_DIR`$/backend/.venv" />
      <excludeFolder url="file://`$MODULE_DIR`$/__pycache__" />
      <excludeFolder url="file://`$MODULE_DIR`$/.agents" />
      <excludeFolder url="file://`$MODULE_DIR`$/.codex" />
    </content>
    <orderEntry type="jdk" jdkName="$sdkName" jdkType="Python SDK" />
    <orderEntry type="sourceFolder" forTests="false" />
  </component>
</module>
"@
Set-Content -Path $imlPath -Value $iml -Encoding UTF8

$vm = Join-Path $env:APPDATA "JetBrains\PyCharmCE2022.2\pycharm64.exe.vmoptions"
$vmText = "-Xmx1536m`r`n-XX:ReservedCodeCacheSize=256m`r`n"
Set-Content -Path $vm -Value $vmText -Encoding UTF8

$jdkPath = Join-Path $env:APPDATA "JetBrains\PyCharmCE2022.2\options\jdk.table.xml"
if (Test-Path $jdkPath) {
    $jdkText = Get-Content -Raw $jdkPath
    if ($jdkText -notmatch [regex]::Escape($sdkName)) {
        $entry = @"
    <jdk version="2">
      <name value="$sdkName" />
      <type value="Python SDK" />
      <version value="Python 3.9.12" />
      <homePath value="$sdkPython" />
      <roots>
        <classPath>
          <root type="composite">
            <root url="file://E:/AILearning/AutoLab/backend/.venv/Lib/site-packages" type="simple" />
            <root url="file://`$APPLICATION_HOME_DIR`$/plugins/python-ce/helpers/python-skeletons" type="simple" />
            <root url="file://`$APPLICATION_HOME_DIR`$/plugins/python-ce/helpers/typeshed/stdlib" type="simple" />
          </root>
        </classPath>
        <sourcePath>
          <root type="composite" />
        </sourcePath>
      </roots>
      <additional ASSOCIATED_PROJECT_PATH="E:/AILearning/AutoLab" />
    </jdk>
"@
        $jdkText = $jdkText -replace '(?s)(\s*</component>\s*</application>\s*)$', "`r`n$entry`r`n  </component>`r`n</application>`r`n"
        Set-Content -Path $jdkPath -Value $jdkText -Encoding UTF8
    }
}

$root = Join-Path $env:LOCALAPPDATA "JetBrains\PyCharmCE2022.2"
if (Test-Path $root) {
    $stamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $targets = @("index", "caches", "python_stubs\cache", "log\indexing-diagnostic")
    foreach ($relative in $targets) {
        $path = Join-Path $root $relative
        if (Test-Path $path) {
            $backup = "$path.backup_$stamp"
            Move-Item -LiteralPath $path -Destination $backup
            Write-Host "Moved $path -> $backup"
        }
    }
}

Write-Host "PyCharm AutoLab memory fix completed." -ForegroundColor Green
Write-Host "Reopen E:\AILearning\AutoLab as a project folder, not run_autolab.py as a single file." -ForegroundColor Green
