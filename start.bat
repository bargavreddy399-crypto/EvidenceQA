@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto setup
if not exist "frontend\node_modules\vite\bin\vite.js" goto setup
echo Starting EvidenceQA. Keep this window open. Press Ctrl+C to stop both services.
".venv\Scripts\python.exe" backend\run.py --with-ui
if errorlevel 1 pause
exit /b
:setup
echo Missing project dependencies. Run setup.bat first.
pause
exit /b 1
