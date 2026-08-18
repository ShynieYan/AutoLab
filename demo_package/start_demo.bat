@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
set "DEMO_MODE=%~1"
if "%DEMO_MODE%"=="" set "DEMO_MODE=development"

echo.
echo [AutoLab Demo] 启动模式：%DEMO_MODE%
echo [AutoLab Demo] 正在检查环境并启动服务……
echo.

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start_demo.ps1" -Mode "%DEMO_MODE%"
set "DEMO_EXIT=%ERRORLEVEL%"
if not "%DEMO_EXIT%"=="0" (
  echo.
  echo [AutoLab Demo] 启动失败。请根据上方提示检查环境和 logs 目录。
  pause
  exit /b %DEMO_EXIT%
)

echo.
echo [AutoLab Demo] 启动完成，可关闭此窗口；服务会继续运行。
echo [AutoLab Demo] 访问地址：http://127.0.0.1:5176/
timeout /t 5 >nul
exit /b 0
