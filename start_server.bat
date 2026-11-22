@echo off
setlocal
cd /d "%~dp0"
set PYTHONPATH=%~dp0
echo ========================================================
echo Starting Scriptify Web Server (Uvicorn)
echo Project Root: %~dp0
echo Python: %~dp0.venv\Scripts\python.exe
echo ========================================================
if exist ".\.venv\Scripts\python.exe" (
    ".\.venv\Scripts\python.exe" -m uvicorn scriptify.api.app:app --host 127.0.0.1 --port 8000 --reload
) else (
    echo Error: Virtual environment python.exe not found at .venv\Scripts\python.exe!
    pause
    exit /b 1
)
