@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
chcp 65001 >nul

if not exist "python\python\python.exe" (
    echo [ChatRoom] Portable package is incomplete: python\python\python.exe missing.
    pause
    exit /b 1
)

if exist "config\.firewall_ready" goto run

net session >nul 2>&1
if not errorlevel 1 goto run

echo [ChatRoom] First run needs administrator rights to allow the firewall port.
echo            Please choose "Yes" in the UAC prompt.
powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -Verb RunAs -Wait"
if errorlevel 1 (
    echo [ChatRoom] Administrator rights were not granted, first-run setup stopped.
    pause
    exit /b 1
)
exit /b 0

:run
"python\python\python.exe" "%~dp0portable_start.py"
if errorlevel 1 pause
exit /b %errorlevel%
