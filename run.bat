@echo off
setlocal
cd /d "%~dp0"

echo ========================================================
echo   Campus Shortest Path Navigation System - Launcher
echo ========================================================

if not exist "venv\Scripts\python.exe" (
    echo [1/3] Creating virtual environment and installing dependencies...
    python -m venv venv
    if errorlevel 1 (
        echo Failed to create virtual environment. Ensure Python is installed and on PATH.
        pause
        exit /b 1
    )
    venv\Scripts\python.exe -m pip install -r requirements.txt
) else (
    echo [1/3] Virtual environment found.
)

echo [2/3] Initializing SQLite database...
venv\Scripts\python.exe -m backend.database

echo [3/3] Starting Flask server at http://127.0.0.1:5000 ...
echo Press Ctrl+C in this window to stop the server.
start /b "" cmd /c "timeout /t 2 /nobreak >nul && start http://127.0.0.1:5000"
venv\Scripts\python.exe -m backend.app
if errorlevel 1 pause

