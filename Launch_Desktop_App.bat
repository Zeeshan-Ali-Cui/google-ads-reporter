@echo off
title Google Ads Multi-Profile Reporter (Desktop)
cd /d "%~dp0"

echo ===================================================
echo   Launching Google Ads Desktop Application...
echo ===================================================
echo.

where python >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Python is not installed or not in PATH.
    echo Please install Python 3.10+ from python.org or Microsoft Store.
    pause
    exit /b 1
)

:: Run the standalone desktop window without touching Chrome
python desktop_app.py

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo Something went wrong while running the app.
    pause
)
