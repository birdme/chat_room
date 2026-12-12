@echo off
title ChatRoom Setup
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
echo ========================================
echo   ChatRoom Offline Setup
echo ========================================
echo.
"%PY%" "%~dp0install.py" %*
set RC=%errorlevel%
echo.
if %RC% neq 0 (
    echo Setup failed, exit code: %RC%
) else (
    echo Setup finished.
)
pause
exit /b %RC%

:nopython
echo Python runtime not found. The setup package may be incomplete.
pause
exit /b 1
