@echo off
rem CodePilot local server launcher (no PowerShell execution policy needed).
rem Serves the UI + API on http://127.0.0.1:8000 and runs Playwright scans.
setlocal
set CODEPILOT_ALLOW_LOOPBACK=1
cd /d "%~dp0"
"D:\Danaconda3\envs\Codepilot\python.exe" -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
if errorlevel 1 (
  echo.
  echo CodePilot server failed to start. See the error above.
  pause
)
