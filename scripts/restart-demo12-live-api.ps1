param([Parameter(Mandatory=$true)][int]$ExpectedProcessId, [int]$ApiPort = 8010, [int]$WebPort = 3010, [string]$Session = 'demo12-live-20261024')
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$logs = Join-Path $root "outputs/$Session/server"
$listener = Get-NetTCPConnection -State Listen -LocalPort $ApiPort
$process = Get-CimInstance Win32_Process -Filter "ProcessId = $ExpectedProcessId"
if ($listener.OwningProcess -ne $ExpectedProcessId -or $process.CommandLine -notmatch "uvicorn services.api.app.main:app.+--port $ApiPort") {
    throw 'The process is not the identified live-test API; nothing stopped.'
}
$runs = Invoke-RestMethod "http://localhost:$ApiPort/v1/harness/runs?limit=20"
if ($runs.runs | Where-Object { $_.status -notin @('completed','failed','stopped','waiting_input') }) {
    throw 'Model work is still active; nothing stopped.'
}
$runs | ConvertTo-Json -Depth 100 | Set-Content -Encoding utf8 (Join-Path $logs ('before-restart-' + (Get-Date -Format 'HHmmss') + '.json'))
Stop-Process -Id $ExpectedProcessId
$env:STATE_STORE_MODE = 'memory'
$env:DATABASE_DSN = ''
$env:LANGGRAPH_CHECKPOINT_DSN = ''
$env:API_CORS_ORIGINS = "http://localhost:$WebPort,http://127.0.0.1:$WebPort"
$stamp = Get-Date -Format 'HHmmss'
$api = Start-Process -FilePath (Join-Path $root '.venv/Scripts/python.exe') -ArgumentList @('-m', 'uvicorn', 'services.api.app.main:app', '--host', '127.0.0.1', '--port', "$ApiPort") -WorkingDirectory $root -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logs "api-retest-$stamp.out.log") -RedirectStandardError (Join-Path $logs "api-retest-$stamp.err.log") -PassThru
Write-Output "Restarted the isolated test API, launcher $($api.Id). Previous public snapshots archived, not restored or replayed."
