@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Please run start.ps1 once to set up Hellix Range.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m hellix.launch --range
if errorlevel 1 pause
