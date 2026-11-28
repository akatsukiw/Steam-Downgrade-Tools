@echo off
chcp 65001 >nul
setlocal
title Push Steam Downgrade Tools to GitHub

cd /d "%~dp0"

echo ============================================================
echo  Push to GitHub: akatsukiw/Steam-Downgrade-Tools
echo ============================================================
echo.

if "%~1"=="" (
  echo Usage:
  echo   1. Create an EMPTY public repo on GitHub:
  echo      https://github.com/new
  echo      name: Steam-Downgrade-Tools
  echo      Do NOT initialize with README
  echo.
  echo   2. Create a Personal Access Token:
  echo      https://github.com/settings/tokens
  echo      Generate new token ^(classic^)
  echo      Check ONLY: repo
  echo.
  echo   3. Drag this bat onto a .txt file containing the token,
  echo      OR run: 推送到GitHub.bat YOUR_TOKEN
  echo.
  pause
  exit /b 1
)

set "TOKEN=%~1"
set "REPO=https://%TOKEN%@github.com/akatsukiw/Steam-Downgrade-Tools.git"

echo Adding remote...
git remote remove origin 2>nul
git remote add origin "%REPO%"

echo Pushing...
git branch -M main
git push -u origin main
set "RC=%ERRORLEVEL%"

echo.
if "%RC%"=="0" (
  echo ============================================================
  echo  SUCCESS!
  echo  https://github.com/akatsukiw/Steam-Downgrade-Tools
  echo ============================================================
) else (
  echo [ERROR] Push failed. Check:
  echo   - Repo exists and is EMPTY
  echo   - Token has 'repo' scope
  echo   - Token is not expired
)

echo.
echo NOTE: token is only in memory, not saved in git config.
pause
