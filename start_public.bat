@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set PYTHONPATH=%~dp0
set SCRIPTIFY_PUBLIC_MODE=true

echo ========================================================
echo Scriptify 1-Click Public Launcher (FastAPI + Cloudflare)
echo Project Root : %~dp0
echo Local Server : http://127.0.0.1:8000
echo Health Check : http://127.0.0.1:8000/api/v1/health
echo Upload Guard : 100 MB max per file (Cloudflare Quick Tunnel)
echo Public Mode  : ENABLED (docs disabled, rate-limited, CSP active)
echo ========================================================

if not exist ".\.venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment python.exe not found at .venv\Scripts\python.exe!
    pause
    exit /b 1
)

REM 1. Locate cloudflared.exe automatically
set "CLOUDFLARED_EXE="
where cloudflared.exe >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    for /f "delims=" %%I in ('where cloudflared.exe') do (
        if not defined CLOUDFLARED_EXE set "CLOUDFLARED_EXE=%%I"
    )
)
if not defined CLOUDFLARED_EXE (
    if exist "C:\Program Files (x86)\cloudflared\cloudflared.exe" (
        set "CLOUDFLARED_EXE=C:\Program Files (x86)\cloudflared\cloudflared.exe"
    )
)
if not defined CLOUDFLARED_EXE (
    if exist "C:\Program Files\cloudflared\cloudflared.exe" (
        set "CLOUDFLARED_EXE=C:\Program Files\cloudflared\cloudflared.exe"
    )
)
if not defined CLOUDFLARED_EXE (
    if exist "%LOCALAPPDATA%\Microsoft\WinGet\Links\cloudflared.exe" (
        set "CLOUDFLARED_EXE=%LOCALAPPDATA%\Microsoft\WinGet\Links\cloudflared.exe"
    )
)

if not defined CLOUDFLARED_EXE (
    echo [ERROR] cloudflared.exe was not found on PATH or in Program Files.
    echo.
    echo Install Cloudflare Tunnel using Winget:
    echo   winget install --id Cloudflare.cloudflared
    echo Or download from:
    echo   https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/
    pause
    exit /b 1
)

echo [INFO] Found cloudflared: "%CLOUDFLARED_EXE%"

REM 2. Launch Scriptify FastAPI server in a dedicated titled window if not already running
".\.venv\Scripts\python.exe" -c "import urllib.request, sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=2).status == 200 else 1)" >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo [INFO] Scriptify Server is already running on http://127.0.0.1:8000
) else (
    echo [INFO] Launching Scriptify Server in dedicated window "Scriptify Server"...
    start "Scriptify Server" cmd /k "cd /d "%~dp0" && set PYTHONPATH=%~dp0 && set SCRIPTIFY_PUBLIC_MODE=true && ".\.venv\Scripts\python.exe" -m uvicorn scriptify.api.app:app --host 127.0.0.1 --port 8000"
)

REM 3. Wait cleanly until http://127.0.0.1:8000/api/v1/health responds
echo [INFO] Waiting for http://127.0.0.1:8000/api/v1/health to become ready...
set /a WAIT_COUNT=0
:wait_health
".\.venv\Scripts\python.exe" -c "import urllib.request, sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=2).status == 200 else 1)" >nul 2>&1
if %ERRORLEVEL% EQU 0 goto health_ready

set /a WAIT_COUNT+=1
if %WAIT_COUNT% GEQ 60 (
    echo [ERROR] Scriptify Server did not respond at http://127.0.0.1:8000/api/v1/health within 120 seconds.
    echo Check the "Scriptify Server" window for details.
    pause
    exit /b 1
)
timeout /t 2 /nobreak >nul
goto wait_health

:health_ready
echo [OK] Scriptify Server is healthy at http://127.0.0.1:8000/api/v1/health!
echo.
echo ========================================================
echo Starting hardened Cloudflare Quick Tunnel...
echo   Protocol: http2 (TCP, no QUIC UDP drops)
echo   Auto-copy URL to clipboard on connect
echo   Auto-reconnect on unexpected tunnel exit
echo   DO NOT press Ctrl+C — close this window to stop
echo ========================================================
echo.

REM 4. Delegate to PowerShell tunnel runner with auto-copy, health verify & reconnect
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\run_tunnel.ps1" -CloudflaredExe "%CLOUDFLARED_EXE%"
