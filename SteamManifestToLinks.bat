@echo off
setlocal
chcp 65001 >nul

rem Store paths in environment variables so spaces and Chinese characters are preserved.
set "BAT_FILE=%~f0"
set "MANIFEST_FILE=%~1"
set "OUTPUT_DIR=%~dp0"

echo Starting embedded conversion script...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -STA -Command "$raw = [System.IO.File]::ReadAllText($env:BAT_FILE); $hash = [string][char]35; $marker = $hash + $hash + $hash + ' PS_SCRIPT_START_7F3A91 ' + $hash + $hash + $hash; $index = $raw.IndexOf($marker, [System.StringComparison]::Ordinal); if ($index -lt 0) { Write-Error 'Embedded PowerShell script was not found.'; exit 1 }; $code = $raw.Substring($index + $marker.Length); & ([scriptblock]::Create($code))"
set "EXIT_CODE=%ERRORLEVEL%"

echo.
if not "%EXIT_CODE%"=="0" echo [NOTICE] Conversion did not complete successfully. Check the error above.
pause
exit /b %EXIT_CODE%

### PS_SCRIPT_START_7F3A91 ###
$ErrorActionPreference = 'Stop'

# Make Chinese text display correctly in Windows PowerShell 5.1.
try {
    $utf8 = [System.Text.UTF8Encoding]::new($false)
    [Console]::InputEncoding = $utf8
    [Console]::OutputEncoding = $utf8
    $OutputEncoding = $utf8
} catch {
    # Continue with the current console encoding if it cannot be changed.
}

Write-Host ''
Write-Host '==================================================' -ForegroundColor Cyan
Write-Host '          Steam 历史清单转 CDN 下载链接' -ForegroundColor Cyan
Write-Host '==================================================' -ForegroundColor Cyan
Write-Host ''

function Get-ManifestPath {
    $path = $env:MANIFEST_FILE
    if (-not [string]::IsNullOrWhiteSpace($path)) {
        return $path.Trim().Trim('"')
    }

    try {
        Add-Type -AssemblyName System.Windows.Forms
        $dialog = New-Object System.Windows.Forms.OpenFileDialog
        $dialog.Title = '请选择 SteamTracking 的 steam_client_win64 清单文件'
        $dialog.Filter = '所有文件 (*.*)|*.*'
        $dialog.Multiselect = $false
        $dialog.CheckFileExists = $true
        $dialog.RestoreDirectory = $true

        if ($dialog.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) {
            return $dialog.FileName
        }
        return $null
    } catch {
        Write-Host '无法打开文件选择窗口，请粘贴清单文件的完整路径。' -ForegroundColor Yellow
        return (Read-Host '清单文件路径').Trim().Trim('"')
    }
}

function Convert-Manifest {
    param(
        [Parameter(Mandatory = $true)]
        [string]$SourcePath,
        [Parameter(Mandatory = $true)]
        [string]$DestinationDirectory
    )

    $SourcePath = [System.IO.Path]::GetFullPath($SourcePath)
    if (-not (Test-Path -LiteralPath $SourcePath -PathType Leaf)) {
        throw "找不到清单文件：$SourcePath"
    }

    $DestinationDirectory = [System.IO.Path]::GetFullPath($DestinationDirectory)
    if (-not (Test-Path -LiteralPath $DestinationDirectory -PathType Container)) {
        New-Item -ItemType Directory -Path $DestinationDirectory -Force | Out-Null
    }

    Write-Host "清单文件：$SourcePath" -ForegroundColor Gray
    Write-Host ''

    $content = [System.IO.File]::ReadAllText($SourcePath)

    # Match a complete KeyValues entry such as: "file" "steamui_websrc_all.zip.xxxxx"
    $pattern = '(?m)^[\t ]*"file"[\t ]+"([^"\r\n]+)"[\t ]*(?://.*)?$'
    $fileMatches = [regex]::Matches($content, $pattern)

    if ($fileMatches.Count -eq 0) {
        throw '没有找到独立的 "file" 项。请确认选择的是 steam_client_win64 清单文件，而不是 GitHub 网页。'
    }

    $files = [System.Collections.Generic.List[string]]::new()
    $seen = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
    $duplicateCount = 0
    $invalidCount = 0

    foreach ($match in $fileMatches) {
        $relativePath = $match.Groups[1].Value.Trim().Replace('\', '/')

        # Accept only relative paths; reject URLs, rooted paths and path traversal.
        if ([string]::IsNullOrWhiteSpace($relativePath) -or
            $relativePath -match '^(https?://|/)' -or
            $relativePath -match '(^|/)\.\.(/|$)' -or
            $relativePath -match '[\r\n"]') {
            $invalidCount++
            continue
        }

        if ($seen.Add($relativePath)) {
            $null = $files.Add($relativePath)
        } else {
            $duplicateCount++
        }
    }

    if ($files.Count -eq 0) {
        throw '清单中没有可用的文件路径。'
    }

    $links = [System.Collections.Generic.List[string]]::new()
    foreach ($relativePath in $files) {
        # Encode each URL path segment separately, preserving slash separators.
        $segments = $relativePath -split '/'
        $encodedSegments = foreach ($segment in $segments) {
            [System.Uri]::EscapeDataString($segment)
        }
        $encodedPath = $encodedSegments -join '/'
        $null = $links.Add("https://cdn.steamstatic.com/client/$encodedPath")
    }

    $linkFile = Join-Path $DestinationDirectory '下载链接输出.txt'

    # Append the report after the URL list in the same file.

    $versionMatch = [regex]::Match($content, '(?m)^[\t ]*"version"[\t ]+"([^"\r\n]+)"')
    $version = if ($versionMatch.Success) { $versionMatch.Groups[1].Value } else { '未识别' }

    $reportLines = @(
        'Steam 清单转换报告',
        '==================================================',
        "清单文件：$SourcePath",
        "清单版本：$version",
        "生成时间：$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')",
        "有效文件数：$($files.Count)",
        "重复项目数：$duplicateCount",
        "跳过的异常项目数：$invalidCount",
        "链接数量：$($links.Count)",
        '',
        '说明：本工具只解析清单并生成 CDN 链接，不会实际下载或验证文件。',
        '下载前请确认清单来自目标历史 Commit，并抽查部分链接。',
        '注意：本报告位于链接列表末尾；导入下载工具时，只导入前面的 URL 行。'
    )

    $outputLines = @($links.ToArray()) + @('', '') + $reportLines
    # UTF-8 with BOM keeps Chinese text readable in Windows Notepad.
    $utf8Bom = [System.Text.UTF8Encoding]::new($true)
    [System.IO.File]::WriteAllLines($linkFile, [string[]]$outputLines, $utf8Bom)

    Write-Host '[完成] 下载链接生成成功！' -ForegroundColor Green
    Write-Host "有效文件数：$($files.Count)" -ForegroundColor Green
    if ($duplicateCount -gt 0) {
        Write-Host "重复项目：$duplicateCount（已自动去重）" -ForegroundColor Yellow
    }
    if ($invalidCount -gt 0) {
        Write-Host "异常项目：$invalidCount（已跳过）" -ForegroundColor Yellow
    }
    if ($files.Count -lt 5) {
        Write-Host '警告：提取数量较少，请确认清单是否完整、是否选对文件。' -ForegroundColor Yellow
    }

    Write-Host ''
    Write-Host "下载链接和转换报告：$linkFile" -ForegroundColor Cyan
    Write-Host '报告已追加在所有下载链接后面。导入下载工具时，请只选取前面的 URL 行。' -ForegroundColor Yellow
}

try {
    $manifestPath = Get-ManifestPath
    if ([string]::IsNullOrWhiteSpace($manifestPath)) {
        throw '没有选择清单文件，操作已取消。'
    }

    $outputDirectory = $env:OUTPUT_DIR
    if ([string]::IsNullOrWhiteSpace($outputDirectory)) {
        $outputDirectory = (Get-Location).Path
    }

    Convert-Manifest -SourcePath $manifestPath -DestinationDirectory $outputDirectory
} catch {
    Write-Host "`n[错误] $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
