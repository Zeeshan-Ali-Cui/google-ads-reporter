@echo off
title Google Ads Multi-Profile Reporter
cd /d "%~dp0"

echo ===================================================
echo     Google Ads Multi-Profile Desktop App
echo ===================================================
echo.

where python >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Python is not installed or not in system PATH.
    pause
    exit /b 1
)

echo Checking dependencies...
python -m pip install -r requirements.txt --quiet
python -m playwright install chromium

echo.
echo Launching Standalone Desktop Application...
echo ===================================================
python desktop_app.py

if %ERRORLEVEL% NEQ 0 (
    echo.
    pause
)
