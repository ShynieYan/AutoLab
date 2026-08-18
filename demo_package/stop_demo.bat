@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

echo.
echo [AutoLab Demo] 正在关闭本次 Demo 启动的服务……
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\stop_demo.ps1"
set "DEMO_EXIT=%ERRORLEVEL%"
echo.
if not "%DEMO_EXIT%"=="0" (
  echo [AutoLab Demo] 未能完整关闭服务，请查看上方提示。
  pause
  exit /b %DEMO_EXIT%
)
echo [AutoLab Demo] 服务已关闭。
timeout /t 3 >nul
exit /b 0
