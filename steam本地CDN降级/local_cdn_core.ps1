param(
    [string]$CDNDir = "",
    [int]$Port = 8000,
    [string]$SteamDir = ""
)

$ErrorActionPreference = 'Stop'
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$coreLog = Join-Path $scriptDir 'cdn_core_log.txt'
"=== $(Get-Date -Format 'HH:mm:ss') core start CDNDir=[$CDNDir] Port=$Port ===" | Out-File -LiteralPath $coreLog -Encoding UTF8

function Write-Line([string]$text, [string]$color = "White") {
    Write-Host $text -ForegroundColor $color
    try { Add-Content -LiteralPath $coreLog -Value "$(Get-Date -Format 'HH:mm:ss') $text" -Encoding UTF8 } catch {}
}

function Get-SteamVersion([string]$dir) {
    $mf = Join-Path $dir "package\steam_client_win64.manifest"
    if (Test-Path -LiteralPath $mf) {
        $line = Get-Content -LiteralPath $mf -TotalCount 5 -ErrorAction SilentlyContinue |
                Where-Object { $_ -match '"version"' } | Select-Object -First 1
        if ($line -and $line -match '"version"\s+"(\d+)"') { return $matches[1] }
    }
    return "未知"
}

function Find-SteamInstalls {
    $found = @{}
    $keys = @(
        @{ Root='HKCU'; Path='Software\Valve\Steam'; Name='SteamPath' },
        @{ Root='HKLM'; Path='SOFTWARE\Valve\Steam'; Name='InstallPath' },
        @{ Root='HKLM'; Path='SOFTWARE\WOW6432Node\Valve\Steam'; Name='InstallPath' }
    )
    foreach ($k in $keys) {
        try {
            $regPath = if ($k.Root -eq 'HKCU') { "HKCU:\$($k.Path)" } else { "HKLM:\$($k.Path)" }
            if (Test-Path -LiteralPath $regPath) {
                $v = (Get-ItemProperty -LiteralPath $regPath -Name $k.Name -ErrorAction SilentlyContinue).$($k.Name)
                if ($v -and (Test-Path -LiteralPath (Join-Path $v 'steam.exe') -PathType Leaf)) {
                    $normalized = [IO.Path]::GetFullPath($v).TrimEnd('\')
                    $found[$normalized] = $true
                }
            }
        } catch {}
    }
    $common = @(
        "$env:ProgramFiles\Steam",
        "${env:ProgramFiles(x86)}\Steam",
        "$env:LOCALAPPDATA\Steam"
    )
    # 自动枚举所有本地盘符的常见 Steam 位置（不写死 C/D/E）
    foreach ($drv in (Get-PSDrive -PSProvider FileSystem -ErrorAction SilentlyContinue)) {
        $root = $drv.Root
        $common += @(
            (Join-Path $root 'Steam'),
            (Join-Path $root 'Program Files\Steam'),
            (Join-Path $root 'Program Files (x86)\Steam')
        )
    }
    foreach ($p in $common) {
        if ($p -and (Test-Path -LiteralPath (Join-Path $p 'steam.exe') -PathType Leaf)) {
            $found[[IO.Path]::GetFullPath($p).TrimEnd('\')] = $true
        }
    }
    return @($found.Keys | Sort-Object)
}

Write-Line "============================================================" "Cyan"
Write-Line " Steam 本地 CDN 降级 " "Cyan"
Write-Line "============================================================" "Cyan"
Write-Line ""

# 1. 定位 CDN 目录
if ([string]::IsNullOrWhiteSpace($CDNDir)) { $CDNDir = Join-Path $scriptDir 'local_cdn' }
$CDNDir = [IO.Path]::GetFullPath($CDNDir).TrimEnd('\')
Write-Line "[1/6] CDN 目录: $CDNDir"

$manifestFile = Join-Path $CDNDir 'steam_client_win64'
if (-not (Test-Path -LiteralPath $manifestFile -PathType Leaf)) {
    Write-Line "[错误] CDN 目录里缺少 steam_client_win64 清单文件" "Red"
    Write-Line "       请把清单文件放进: $CDNDir" "Red"
    Read-Host "按回车退出"
    exit 1
}

# 读清单，解析出需要的文件（vz 优先，没有则 file）+ 大小
Write-Line "       正在读取清单，核对文件是否齐全..."
$content = Get-Content -LiteralPath $manifestFile -Raw -Encoding UTF8
$need = @()
foreach ($m in [regex]::Matches($content, '"file"\s+"([^"]+)"')) {
    $start = $m.Index
    $next = $null
    foreach ($m2 in [regex]::Matches($content, '"file"\s+"([^"]+)"')) {
        if ($m2.Index -gt $start) { $next = $m2.Index; break }
    }
    $end = if ($next) { $next } else { $content.Length }
    $seg = $content.Substring($start, $end - $start)
    $vz = [regex]::Match($seg, '"zipvz"\s+"([^"]+)"')
    if ($vz.Success) {
        $fname = $vz.Groups[1].Value
        $sz = [regex]::Match($vz.Groups[1].Value, '_(\d+)$')
        $expectSize = if ($sz.Success) { [long]$sz.Groups[1].Value } else { 0 }
        $hm = [regex]::Match($seg, '"sha2vz"\s+"([^"]+)"')
        $expectHash = if ($hm.Success) { $hm.Groups[1].Value } else { '' }
    } else {
        $fname = $m.Groups[1].Value
        $sz = [regex]::Match($seg, '"size"\s+"(\d+)"')
        $expectSize = if ($sz.Success) { [long]$sz.Groups[1].Value } else { 0 }
        $hm = [regex]::Match($seg, '"sha2"\s+"([^"]+)"')
        $expectHash = if ($hm.Success) { $hm.Groups[1].Value } else { '' }
    }
    $need += [pscustomobject]@{ Name=$fname; Size=$expectSize; Hash=$expectHash }
}

$missing = @()
$wrongSize = @()
$wrongHash = @()
$checkedHash = 0
foreach ($item in $need) {
    $p = Join-Path $CDNDir $item.Name
    if (-not (Test-Path -LiteralPath $p -PathType Leaf)) {
        $missing += $item.Name
        continue
    }
    $actualSize = (Get-Item -LiteralPath $p).Length
    if ($item.Size -gt 0 -and $actualSize -ne $item.Size) {
        $wrongSize += "$($item.Name) (期望 $($item.Size)，实际 $actualSize)"
        continue
    }
    # 大小对了再算 SHA256（清单里的 sha2 / sha2vz 是真实内容哈希）
    if ($item.Hash) {
        $checkedHash++
        Write-Line "       校验 SHA256: $($item.Name.Substring(0,[Math]::Min(38,$item.Name.Length)))..."
        $ha = [System.Security.Cryptography.SHA256]::Create()
        try {
            $fs = [IO.File]::OpenRead($p)
            try { $actualHash = [BitConverter]::ToString($ha.ComputeHash($fs)).Replace('-','').ToLowerInvariant() }
            finally { $fs.Close() }
        } finally { $ha.Dispose() }
        if ($actualHash -ne $item.Hash.ToLowerInvariant()) {
            $wrongHash += "$($item.Name) (清单 $($item.Hash.Substring(0,16))... 实际 $($actualHash.Substring(0,16))...)"
        }
    }
}
Write-Line "       清单要求 $($need.Count) 个包，检查完成"
if ($missing.Count -gt 0) {
    Write-Line "[错误] 缺 $($missing.Count) 个文件：" "Red"
    foreach ($n in $missing) { Write-Line "       $n" "Red" }
    Read-Host "按回车退出"
    exit 1
}
if ($wrongSize.Count -gt 0) {
    Write-Line "[错误] $($wrongSize.Count) 个文件大小不符：" "Red"
    foreach ($n in $wrongSize) { Write-Line "       $n" "Red" }
    Write-Line "       这些文件下载不完整，必须重新下载" "Red"
    Read-Host "按回车退出"
    exit 1
}
if ($wrongHash.Count -gt 0) {
    Write-Line "[错误] $($wrongHash.Count) 个文件 SHA256 不符（内容损坏或版本不对）：" "Red"
    foreach ($n in $wrongHash) { Write-Line "       $n" "Red" }
    Read-Host "按回车退出"
    exit 1
}
Write-Line "       ✓ 全部 $($need.Count) 个文件齐全，大小 + SHA256（$checkedHash 个）全部正确" "Green"

# 2. 选择 Steam 安装
if (-not [string]::IsNullOrWhiteSpace($SteamDir)) {
    # 指定了目录，直接用，不扫描不询问
    if (-not (Test-Path -LiteralPath (Join-Path $SteamDir 'steam.exe') -PathType Leaf)) {
        Write-Line "[错误] 指定的 Steam 目录里没有 steam.exe: $SteamDir" "Red"
        Read-Host "按回车退出"
        exit 1
    }
    $steamDir = [IO.Path]::GetFullPath($SteamDir).TrimEnd('\')
    Write-Line "[2/6] 使用指定目录: $steamDir (版本 $(Get-SteamVersion $steamDir))" "Green"
} else {
Write-Line "[2/6] 扫描 Steam 安装目录..."
$installs = @(Find-SteamInstalls)
if ($installs.Count -eq 0) {
    Write-Line "[错误] 没找到任何 Steam 安装" "Red"
    Read-Host "按回车退出"
    exit 1
}
if ($installs.Count -eq 1) {
    $steamDir = $installs[0]
    Write-Line "       唯一安装: $steamDir (版本 $(Get-SteamVersion $steamDir))" "Green"
} else {
    Write-Line "       发现 $($installs.Count) 个 Steam 安装，请选择要降级的:" "Yellow"
    for ($i = 0; $i -lt $installs.Count; $i++) {
        Write-Line "         [$($i+1)] $($installs[$i])  (版本 $(Get-SteamVersion $installs[$i]))"
    }
    $sel = Read-Host "       输入编号 [1-$($installs.Count)]"
    $idx = 0
    if ([int]::TryParse($sel, [ref]$idx) -and $idx -ge 1 -and $idx -le $installs.Count) {
        $steamDir = $installs[$idx - 1]
    } else {
        Write-Line "[错误] 无效选择" "Red"
        Read-Host "按回车退出"
        exit 1
    }
    Write-Line "       已选: $steamDir" "Green"
}
}

# 3. 关闭 Steam 进程
Write-Line "[3/6] 关闭 Steam 进程..."
foreach ($proc in @('steam.exe','steamwebhelper.exe','steamerrorreporter.exe','SteamService.exe')) {
    Get-Process -Name ($proc -replace '\.exe$','') -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
}
Start-Sleep -Seconds 2

# 4. 备份 steam.cfg
Write-Line "[4/6] 处理 steam.cfg (临时移走以允许更新)..."
$cfg = Join-Path $steamDir 'steam.cfg'
$cfgBak = Join-Path $steamDir 'steam.cfg.localcdn.bak'
if (Test-Path -LiteralPath $cfg) {
    Copy-Item -LiteralPath $cfg -Destination $cfgBak -Force
    Remove-Item -LiteralPath $cfg -Force
    Write-Line "       已备份到 steam.cfg.localcdn.bak"
} else {
    Write-Line "       原本没有 steam.cfg"
}

# 5. 启动本地 HTTP 服务器 (PowerShell HttpListener，无 Python)
Write-Line "[5/6] 启动本地 HTTP 服务 (端口 $Port)..."
$serverScript = Join-Path $scriptDir '_local_cdn_server.ps1'
if (-not (Test-Path -LiteralPath $serverScript)) {
    Write-Line "[错误] 找不到服务器脚本: $serverScript" "Red"
    Read-Host "按回车退出"
    exit 1
}
Write-Line "       服务器脚本: $serverScript"
$serverProc = Start-Process -FilePath 'powershell.exe' `
    -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',"`"$serverScript`"",'-CDNDir',"`"$CDNDir`"",'-Port',"$Port") `
    -PassThru -WindowStyle Hidden
Write-Line "       服务进程 PID: $($serverProc.Id)"
Start-Sleep -Seconds 3

# 检查进程是否存活
if ($serverProc.HasExited) {
    Write-Line "[错误] 服务器进程已退出 (ExitCode $($serverProc.ExitCode))" "Red"
    Write-Line "       查看 $scriptDir\_server_debug.log"
    Read-Host "按回车退出"
    exit 1
}
# 检查端口
$listen = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if (-not $listen) {
    Write-Line "[错误] 端口 $Port 没有监听（可能被占用或服务启动失败）" "Red"
    Write-Line "       查看 $scriptDir\_server_debug.log"
    Stop-Process -Id $serverProc.Id -Force -ErrorAction SilentlyContinue
    Read-Host "按回车退出"
    exit 1
}
Write-Line "       端口 $Port 已在监听" "Green"

# 探测服务是否就绪
$ready = $false
for ($i = 0; $i -lt 10; $i++) {
    try {
        $r = Invoke-WebRequest -Uri "http://127.0.0.1:$Port/steam_client_win64" -UseBasicParsing -TimeoutSec 3 -ErrorAction Stop
        if ($r.StatusCode -eq 200) { $ready = $true; break }
    } catch { Start-Sleep -Milliseconds 500 }
}
if (-not $ready) {
    Write-Line "[错误] 本地 HTTP 服务启动失败" "Red"
    Stop-Process -Id $serverProc.Id -Force -ErrorAction SilentlyContinue
    Read-Host "按回车退出"
    exit 1
}
Write-Line "       服务就绪: http://127.0.0.1:$Port" "Green"

# 6. 运行降级命令
Write-Line "[6/6] 运行 Steam 降级命令..." "Green"
Write-Line "       目标目录: $steamDir"
Write-Line "       注意: steam.exe 会立即返回，后台 updater 仍需下载+解压"
Write-Line ""

$bootstrapLog = Join-Path $steamDir 'logs\bootstrap_log.txt'
# 记录启动前的日志行数，用于判断新事件
$beforeLines = 0
if (Test-Path -LiteralPath $bootstrapLog) {
    $beforeLines = (Get-Content -LiteralPath $bootstrapLog -ErrorAction SilentlyContinue | Measure-Object -Line).Lines
}

Push-Location $steamDir
try {
    & (Join-Path $steamDir 'steam.exe') -forcesteamupdate -forcepackagedownload `
        -overridepackageurl "http://127.0.0.1:$Port" -exitsteam -textmode
} finally {
    Pop-Location
}
Write-Line "       steam.exe 前台已返回，等待后台更新完成..."

# 轮询等待更新完成（关键：不能提前关服务器）
$maxWait = 180
$waited = 0
$updateDone = $false
$downloadStarted = $false
while ($waited -lt $maxWait) {
    Start-Sleep -Seconds 2
    $waited += 2
    if (Test-Path -LiteralPath $bootstrapLog) {
        $tail = Get-Content -LiteralPath $bootstrapLog -Tail 60 -ErrorAction SilentlyContinue
        $joined = $tail -join "`n"
        # 检测下载开始
        if ($joined -match '正在下载更新|Downloading manifest|Found pending update') { $downloadStarted = $true }
        # 检测完成标志
        if ($joined -match '更新完成，正在启动 Steam|Committing NTFS transaction') {
            $updateDone = $true
            break
        }
        # 检测明确失败
        if ($joined -match 'Cancelling download') {
            Write-Line "       [警告] 检测到下载被取消" "Yellow"
            break
        }
    }
    # 每 20 秒报告进度
    if ($waited % 20 -eq 0) {
        $prog = ""
        $lastLine = Get-Content -LiteralPath $bootstrapLog -Tail 1 -ErrorAction SilentlyContinue
        if ($lastLine) { $prog = $lastLine }
        Write-Line "       等待中... ${waited}s  $prog"
    }
}

if ($updateDone) {
    Write-Line "       更新完成！(等待 ${waited}s)" "Green"
} else {
    Write-Line "       等待超时或未检测到完成标志 (${waited}s)，检查日志" "Yellow"
}

# 收尾
Write-Line ""
Write-Line "=== 收尾 ===" "Cyan"
Stop-Process -Id $serverProc.Id -Force -ErrorAction SilentlyContinue
Write-Line "本地 HTTP 服务已关闭"

# 恢复 cfg (仅更新成功时写，避免锁住失败状态)
if ($updateDone) {
    $cfgContent = "BootStrapperInhibitAll=Enable`r`nBootStrapperForceSelfUpdate=Disable`r`n"
    [IO.File]::WriteAllText($cfg, $cfgContent, (New-Object Text.UTF8Encoding $false))
    Write-Line "已写入 steam.cfg 防止自动更新" "Green"
} else {
    Write-Line "未确认更新成功，暂不写 steam.cfg（保留可重试状态）" "Yellow"
}

$newVer = Get-SteamVersion $steamDir
Write-Line ""
Write-Line "当前版本: $newVer" "Yellow"
Write-Line "验证方法: 查看 $steamDir\logs\bootstrap_log.txt 尾部" 
Write-Line "          成功标志: 'Found pending update' + '更新完成'"
Write-Line "          真降级铁证: steam.exe 文件时间应回到旧版构建日期"
Write-Line ""
if (Test-Path -LiteralPath $cfgBak) {
    Write-Line "原 steam.cfg 备份在: $cfgBak" "Gray"
}
Read-Host "按回车退出"
