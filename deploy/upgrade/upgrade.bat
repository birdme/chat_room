@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title ChatRoom Upgrade

set "TARGET=%~1"
if defined TARGET if exist "%TARGET%\" goto validate

if exist "C:\ChatRoom\python\python\python.exe" set "TARGET=C:\ChatRoom"
if not defined TARGET set "TARGET=C:\ChatRoom"
set /p "TARGET=ChatRoom directory [%TARGET%]: "
if not defined TARGET set "TARGET=C:\ChatRoom"

:validate
if not exist "%TARGET%\python\python\python.exe" (
    echo [ChatRoom] python\python\python.exe was not found under:
    echo            %TARGET%
    echo            Please check the installation directory.
    pause
    exit /b 1
)
if not exist "%TARGET%\app\backend\serve.py" (
    echo [ChatRoom] app\backend\serve.py was not found under:
    echo            %TARGET%
    echo            This does not look like a ChatRoom installation.
    pause
    exit /b 1
)

set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
chcp 65001 >nul 2>&1
"%TARGET%\python\python\python.exe" "%~dp0upgrade.py" --dir "%TARGET%"
set "CODE=%errorlevel%"
if not "%CODE%"=="0" (
    echo.
    echo [ChatRoom] Upgrade failed with exit code %CODE%.
)
pause
exit /b %CODE%
