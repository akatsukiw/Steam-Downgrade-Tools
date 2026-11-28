@echo off
setlocal enabledelayedexpansion
title Steam 清单转下载链接

set "MF=%~1"
if "%MF%"=="" (
  echo.
  echo   请把清单文件拖到本 bat 文件上，
  echo   或把完整路径粘贴到下面后回车。
  echo.
  set /p "MF=清单文件路径: "
)
set "MF=%MF:"=%"

if not exist "%MF%" (
  echo.
  echo [错误] 找不到文件:
  echo   %MF%
  echo.
  pause
  exit /b 1
)

echo.
echo 输入文件: %MF%

set "OUT=%~dp0下载链接输出.txt"
set "TMPF=%~dp0_dl_tmp.txt"
if exist "%OUT%" del "%OUT%"
if exist "%TMPF%" del "%TMPF%"

echo Steam 清单转 CDN 下载链接 > "%TMPF%"
echo 来源: %MF% >> "%TMPF%"
echo ============================================================ >> "%TMPF%"
echo. >> "%TMPF%"

set /a N=0
for /f "usebackq tokens=*" %%A in (`findstr /c:"file" "%MF%"`) do (
  for /f "tokens=2" %%B in ("%%A") do (
    set /a N+=1
    echo https://cdn.steamstatic.com/client/%%~B >> "%TMPF%"
  )
)

echo. >> "%TMPF%"
echo 共提取 !N! 条链接 >> "%TMPF%"

set "OUTENV=%OUT%"
set "TMPENV=%TMPF%"
powershell -NoProfile -Command "$c=Get-Content -Raw -Encoding Default -LiteralPath $env:TMPENV; [System.IO.File]::WriteAllText($env:OUTENV,$c,(New-Object System.Text.UTF8Encoding $false))"
if exist "%TMPF%" del "%TMPF%"

echo.
echo 完成！共提取 !N! 条链接
echo 输出文件: %OUT%
echo.
pause
