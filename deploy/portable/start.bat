@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
chcp 65001 >nul 2>&1
title ChatRoom

if not exist "python\python\python.exe" (
    echo [ChatRoom] Portable package is incomplete: python\python\python.exe missing.
    pause
    exit /b 1
)

rem Already elevated, or firewall was handled before: never elevate again.
if /i "%~1"=="--elevated" goto run
if /i "%~1"=="--no-elevate" goto run
if exist "config\.firewall_ready" goto run

rem Reliable admin check. "net session" can fail even when elevated
rem (e.g. Server service disabled), which used to cause an endless UAC loop.
set "CHATROOM_IS_ADMIN="
for /f "delims=" %%A in ('powershell -NoProfile -ExecutionPolicy Bypass -Command "[bool](([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator))" 2^>nul') do set "CHATROOM_IS_ADMIN=%%A"
if /i "%CHATROOM_IS_ADMIN%"=="True" goto run

echo [ChatRoom] First run asks for administrator rights ONCE to allow the firewall port.
echo            Choose "Yes" in the UAC prompt.
echo            If you choose "No", ChatRoom still starts for this PC only.
echo.
set "CHATROOM_ELEVATED=1"
powershell -NoProfile -ExecutionPolicy Bypass -Command "try { $p = Start-Process -FilePath '%~f0' -ArgumentList '--elevated' -Verb RunAs -PassThru -Wait; exit $p.ExitCode } catch { exit 1 }"
if errorlevel 1 (
    echo [ChatRoom] Administrator rights not granted; starting without a firewall rule.
    echo            Other PCs on the LAN may not be able to connect.
    echo.
    goto run
)
exit /b 0

:run
"python\python\python.exe" "%~dp0portable_start.py"
if errorlevel 1 pause
exit /b %errorlevel%
