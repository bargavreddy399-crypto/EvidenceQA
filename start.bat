@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo ============================================================
echo   Starting EvidenceQA (Backend :8000 + Frontend :5173)
echo ============================================================

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found. Please run setup.bat first.
    pause
    exit /b 1
)

echo Starting FastAPI backend on http://127.0.0.1:8000 ...
start "EvidenceQA Backend" cmd /k "cd /d "%~dp0backend" && "%~dp0.venv\Scripts\python.exe" run.py"

timeout /t 2 /nobreak >nul

echo Starting Vite React frontend on http://localhost:5173 ...
start "EvidenceQA Frontend" cmd /k "cd /d "%~dp0frontend" && call npm.cmd run dev"

timeout /t 3 /nobreak >nul
start "" "http://localhost:5173"

echo.
echo EvidenceQA is running!
echo   Frontend: http://localhost:5173
echo   Backend:  http://127.0.0.1:8000/docs
echo.
echo Close the two server windows to stop EvidenceQA.
