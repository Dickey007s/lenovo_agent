$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$logs = Join-Path $root 'outputs/ui-refinement-20261022/preview'
New-Item -ItemType Directory -Force -Path $logs | Out-Null
foreach ($port in @(3000, 8000)) {
    if (Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue) {
        throw "Port $port is occupied; no existing service was changed."
    }
}
$env:STATE_STORE_MODE = 'memory'
$env:DATABASE_DSN = ''
$env:LANGGRAPH_CHECKPOINT_DSN = ''
$env:LLM_API_KEY = 'preview-disabled'
$env:LLM_BASE_URL = 'http://127.0.0.1:9'
$env:API_CORS_ORIGINS = 'http://localhost:3000'
$env:NEXT_PUBLIC_API_BASE_URL = 'http://localhost:8000'
$env:NEXT_DIST_DIR = '.next-ui-refinement-preview'
$api = Start-Process -FilePath (Join-Path $root '.venv/Scripts/python.exe') -ArgumentList @('-m', 'uvicorn', 'services.api.app.main:app', '--host', '127.0.0.1', '--port', '8000') -WorkingDirectory $root -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logs 'api.out.log') -RedirectStandardError (Join-Path $logs 'api.err.log') -PassThru
$web = Start-Process -FilePath (Get-Command node).Source -ArgumentList @('node_modules/next/dist/bin/next', 'dev', '--webpack', '--hostname', '127.0.0.1', '--port', '3000') -WorkingDirectory (Join-Path $root 'apps/web') -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logs 'web.out.log') -RedirectStandardError (Join-Path $logs 'web.err.log') -PassThru
Write-Output "API PID: $($api.Id); Web PID: $($web.Id); URL: http://localhost:3000; memory preview only, model access disabled, no historical runs loaded."
