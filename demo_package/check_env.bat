@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

echo.
echo [AutoLab Demo] 环境检查
echo.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\check_env.ps1"
set "DEMO_EXIT=%ERRORLEVEL%"
echo.
if "%DEMO_EXIT%"=="0" (
  echo [AutoLab Demo] 环境检查通过。
) else (
  echo [AutoLab Demo] 环境检查未通过，请处理标记为 FAIL 的项目。
)
pause
exit /b %DEMO_EXIT%
