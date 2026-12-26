@echo off
setlocal EnableExtensions
echo ============================================================
echo   EvidenceQA - First-Time Setup (Lightweight Local Mode)
echo ============================================================
echo.

cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python is not installed or not on PATH.
    echo Please install Python 3.10+ from https://www.python.org/
    pause
    exit /b 1
)

where node >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Node.js is not installed or not on PATH.
    echo Please install Node.js LTS from https://nodejs.org/
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/4] Creating Python virtual environment (.venv)...
    python -m venv .venv
) else (
    echo [1/4] Reusing existing virtual environment (.venv)...
)

echo [2/4] Installing lightweight Python backend dependencies...
".venv\Scripts\python.exe" -m pip install -r backend\requirements.txt
if errorlevel 1 (
    echo [ERROR] Failed to install backend packages.
    pause
    exit /b 1
)

echo [3/4] Initializing SQLite database...
".venv\Scripts\python.exe" scripts\init_db.py

if not exist ".env" (
    copy .env.example .env >nul
    echo Created .env from .env.example
)

echo [4/4] Installing frontend dependencies (npm.cmd)...
pushd frontend
call npm.cmd install
popd
if errorlevel 1 (
    echo [ERROR] Failed to install frontend packages.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo   Setup complete! Run start.bat to launch EvidenceQA.
echo ============================================================
pause
