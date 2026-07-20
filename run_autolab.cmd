@echo off
setlocal
cd /d "%~dp0"
title AutoLab Launcher

echo [AutoLab] Working directory: %CD%
echo [AutoLab] Preparing services. Please keep this window open.
echo.

if exist "%~dp0backend\.venv\Scripts\python.exe" goto run_venv

where py.exe >nul 2>nul
if not errorlevel 1 goto run_py

where python.exe >nul 2>nul
if not errorlevel 1 goto run_python

echo [AutoLab] ERROR: Python was not found.
echo Install Python 3.9 or later, then run this launcher again.
goto failed

:run_venv
echo [AutoLab] Python: backend\.venv\Scripts\python.exe
"%~dp0backend\.venv\Scripts\python.exe" -u "%~dp0run_autolab.py"
goto finished

:run_py
echo [AutoLab] Python: py -3
py -3 -u "%~dp0run_autolab.py"
goto finished

:run_python
echo [AutoLab] Python: python
python -u "%~dp0run_autolab.py"
goto finished

:finished
set "AUTOLAB_EXIT_CODE=%ERRORLEVEL%"
if "%AUTOLAB_EXIT_CODE%"=="0" goto normal_exit
echo.
echo [AutoLab] Startup failed with exit code %AUTOLAB_EXIT_CODE%.
if exist "%~dp0autolab_startup_error.log" (
  echo [AutoLab] Detailed error:
  type "%~dp0autolab_startup_error.log"
)
goto failed

:failed
echo.
echo The window will stay open so the error can be inspected.
pause
exit /b 1

:normal_exit
echo.
echo [AutoLab] Services stopped normally.
pause
exit /b 0
