@echo off
title ChatRoom Uninstall
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
set "PY=%~dp0python\python\python.exe"
if exist "%PY%" goto run
where python >nul 2>nul
if errorlevel 1 goto nopython
set "PY=python"

:run
chcp 65001 >nul
"%PY%" "%~dp0uninstall.py" %*
set RC=%errorlevel%
echo.
if %RC% neq 0 (
    echo Uninstall failed, exit code: %RC%
) else (
    echo Uninstall finished.
)
pause
exit /b %RC%

:nopython
echo Python runtime not found. Uninstall cannot continue.
pause
exit /b 1
