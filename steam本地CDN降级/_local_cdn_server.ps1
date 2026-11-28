param(
    [Parameter(Mandatory=$true)][string]$CDNDir,
    [int]$Port = 8000
)

$ErrorActionPreference = 'Stop'
$logFile = Join-Path $PSScriptRoot '_server_debug.log'
function SrvLog([string]$m){ try { Add-Content -LiteralPath $logFile -Value "$(Get-Date -Format 'HH:mm:ss') $m" -Encoding UTF8 } catch {} }
SrvLog "=== server start CDNDir=[$CDNDir] Port=$Port ==="

try {
    $prefix = "http://127.0.0.1:$Port/"
    $listener = New-Object System.Net.HttpListener
    $listener.Prefixes.Add($prefix)
    $listener.Start()
    SrvLog "listener started OK"
} catch {
    SrvLog "FATAL listener start failed: $($_.Exception.Message)"
    throw
}

$root = [IO.Path]::GetFullPath($CDNDir)
SrvLog "root=[$root]"

while ($listener.IsListening) {
    $ctx = $listener.GetContext()
    try {
        $rel = $ctx.Request.Url.AbsolutePath.TrimStart('/')
        $rel = [Uri]::UnescapeDataString($rel)
        $target = [IO.Path]::GetFullPath((Join-Path $root $rel))

        if (-not $target.StartsWith($root, [StringComparison]::OrdinalIgnoreCase)) {
            $ctx.Response.StatusCode = 403
        }
        elseif (-not (Test-Path -LiteralPath $target -PathType Leaf)) {
            $ctx.Response.StatusCode = 404
        }
        else {
            $fs = [IO.File]::OpenRead($target)
            try {
                $length = $fs.Length
                $start = [long]0
                $end = [long]($length - 1)
                $range = $ctx.Request.Headers['Range']
                if ($range -and $range -match 'bytes=(\d+)-(\d*)') {
                    $start = [long]$matches[1]
                    if ($end -ge $length) { $end = [long]($length - 1) }
                    if ($matches[2] -ne '') { $end = [long]$matches[2] }
                    if ($start -le $end -and $start -lt $length) {
                        $ctx.Response.StatusCode = 206
                        $ctx.Response.Headers['Content-Range'] = "bytes $start-$end/$length"
                    } else {
                        $start = 0
                        $end = [long]($length - 1)
                    }
                }
                $count = $end - $start + 1
                $ctx.Response.ContentLength64 = $count
                $ctx.Response.Headers['Accept-Ranges'] = 'bytes'
                $ctx.Response.Headers['Cache-Control'] = 'no-cache'
                if ($ctx.Request.HttpMethod -ne 'HEAD') {
                    [void]$fs.Seek($start, [IO.SeekOrigin]::Begin)
                    $buffer = New-Object byte[] 65536
                    $remaining = $count
                    while ($remaining -gt 0) {
                        $want = [int][Math]::Min([long]$buffer.Length, $remaining)
                        $read = $fs.Read($buffer, 0, $want)
                        if ($read -le 0) { break }
                        $ctx.Response.OutputStream.Write($buffer, 0, $read)
                        $remaining -= $read
                    }
                }
            }
            finally {
                $fs.Close()
            }
        }
    }
    catch {
        try { $ctx.Response.StatusCode = 500 } catch {}
    }
    finally {
        try { $ctx.Response.Close() } catch {}
    }
}
