param([int]$WebPort=3000, [int]$ApiPort=8000)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
if ($WebPort -eq $ApiPort) { throw 'WebPort and ApiPort must differ.' }
foreach ($port in @($WebPort, $ApiPort)) {
    if (Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue) { throw "Port $port is occupied. Choose different -WebPort / -ApiPort values; no existing service was stopped." }
}
$python = Join-Path $root '.venv/Scripts/python.exe'
$web = Join-Path $root 'apps/web'
$next = Join-Path $web 'node_modules/next/dist/bin/next'
if (!(Test-Path $python) -or !(Test-Path $next)) { throw 'Run Setup.ps1 first.' }
if (!(Test-Path (Join-Path $root '.env'))) { throw 'Restore private configuration first with Restore-Private.ps1.' }
$logs = Join-Path $root ('.runtime/migration-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Path $logs -Force | Out-Null
$names = @('STATE_STORE_MODE','DATABASE_DSN','LANGGRAPH_CHECKPOINT_DSN','API_CORS_ORIGINS','NEXT_PUBLIC_API_BASE_URL','NEXT_DIST_DIR','NODE_ENV')
$old = @{}
foreach ($name in $names) { $old[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }
$owned = @()
try {
    $env:STATE_STORE_MODE = 'memory'
    $env:DATABASE_DSN = ''
    $env:LANGGRAPH_CHECKPOINT_DSN = ''
    $env:API_CORS_ORIGINS = "http://localhost:$WebPort,http://127.0.0.1:$WebPort"
    $env:NEXT_PUBLIC_API_BASE_URL = "http://127.0.0.1:$ApiPort"
    $env:NEXT_DIST_DIR = '.next-migration'
    $env:NODE_ENV = 'development'
    $api = Start-Process -FilePath $python -ArgumentList @('-m','uvicorn','services.api.app.main:app','--host','127.0.0.1','--port',"$ApiPort") -WorkingDirectory $root -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logs 'api.log') -RedirectStandardError (Join-Path $logs 'api.err.log')
    $owned += $api
    $front = Start-Process -FilePath (Get-Command node).Source -ArgumentList @(('"' + $next + '"'),'dev','--webpack','--hostname','127.0.0.1','--port',"$WebPort") -WorkingDirectory $web -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logs 'web.log') -RedirectStandardError (Join-Path $logs 'web.err.log')
    $owned += $front
    foreach ($url in @("http://127.0.0.1:$ApiPort/v1/health", "http://127.0.0.1:$WebPort/")) {
        $deadline = (Get-Date).AddSeconds(180)
        $ready = $false
        while ((Get-Date) -lt $deadline) {
            if ($api.HasExited -or $front.HasExited) { throw "A server exited. Check logs: $logs" }
            try { $response = Invoke-WebRequest -UseBasicParsing -Uri $url -TimeoutSec 5; if ($response.StatusCode -eq 200) { $ready=$true; break } } catch {}
            Start-Sleep -Seconds 2
        }
        if (!$ready) { throw "Service did not become ready: $url. Logs: $logs" }
    }
    @{api_pid=$api.Id;web_pid=$front.Id;api_port=$ApiPort;web_port=$WebPort;root=$root} | ConvertTo-Json | Set-Content (Join-Path $logs 'processes.json')
    Write-Host "Ready: http://localhost:$WebPort/"
    Write-Host "Logs: $logs"
    Write-Host 'This launch uses in-memory history. Restarting clears task history, not source files.'
} catch {
    foreach ($proc in $owned) { if (!$proc.HasExited) { Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue } }
    throw
} finally {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $old[$name], 'Process') }
}
