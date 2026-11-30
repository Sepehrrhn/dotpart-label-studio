@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Apply-DotpartUpdate.ps1"
if errorlevel 1 (
  echo.
  echo Update failed. Read the message above before trying again.
  pause
  exit /b 1
)
echo.
pause
