@echo off
setlocal enabledelayedexpansion
title Manifest to CDN Download Links

set "MF=%~1"
if "%MF%"=="" (
  echo.
  echo  Drag and drop the manifest file onto this .bat file,
  echo  OR type/paste the full path below and press Enter.
  echo.
  set /p "MF=Manifest path: "
)

set "MF=%MF:"=%"

if not exist "%MF%" (
  echo.
  echo [ERROR] File not found:
  echo   %MF%
  echo.
  pause
  exit /b 1
)

echo.
echo Input file: %MF%

set "OUT=%~dp0download_links.txt"
if exist "%OUT%" del "%OUT%"

echo Steam manifest to CDN download links > "%OUT%"
for %%F in ("%MF%") do echo Source: %%~sF >> "%OUT%"
echo ============================================================ >> "%OUT%"
echo. >> "%OUT%"

set /a N=0
for /f "usebackq tokens=*" %%A in (`findstr /c:"file" "%MF%"`) do (
  for /f "tokens=2" %%B in ("%%A") do (
    set /a N+=1
    echo https://cdn.steamstatic.com/client/%%~B >> "%OUT%"
  )
)

echo. >> "%OUT%"
echo Total links: !N! >> "%OUT%"

echo.
echo Done. Extracted !N! links.
echo Output: %OUT%
echo.
type "%OUT%"
echo.
pause
