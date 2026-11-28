@echo off
chcp 936 >nul
setlocal enabledelayedexpansion
title Steam Local CDN Downgrade

set "SCRIPTDIR=%~dp0"
set "LOG=%SCRIPTDIR%cdn_downgrade_log.txt"

echo ============================================================
echo  Steam Local CDN Downgrade - No Python Required
echo ============================================================ > "%LOG%"
echo ScriptDir: %SCRIPTDIR% >> "%LOG%"
echo Arg1 raw: [%1] >> "%LOG%"
echo Arg1 clean: [%~1] >> "%LOG%"

rem --- resolve CDN folder ---
set "CDNDIR=%~1"
if "%CDNDIR%"=="" set "CDNDIR=%SCRIPTDIR%local_cdn"
rem strip trailing backslash
if "%CDNDIR:~-1%"=="\" set "CDNDIR=%CDNDIR:~0,-1%"

echo CDN folder resolved: %CDNDIR% >> "%LOG%"
echo.
echo CDN folder : %CDNDIR%
echo Log file   : %LOG%
echo.

rem --- folder existence check only (manifest check done in core.ps1 via Test-Path) ---
if not exist "%CDNDIR%\" (
  echo [ERROR] CDN folder does not exist:
  echo   %CDNDIR%
  echo [ERROR] folder missing >> "%LOG%"
  echo.
  pause
  exit /b 1
)

echo [OK] CDN folder exists, launching PowerShell core... >> "%LOG%"
echo Launching PowerShell core script...
echo.

powershell -NoProfile -ExecutionPolicy Bypass -File "%SCRIPTDIR%local_cdn_core.ps1" -CDNDir "%CDNDIR%" -Port 8000
set "RC=%ERRORLEVEL%"
echo PowerShell exit code: %RC% >> "%LOG%"

echo.
if not "%RC%"=="0" (
  echo [WARN] PowerShell exited with code %RC%
  echo        Check log: %LOG%
)
echo Done. Log saved to: %LOG%
echo.
pause
