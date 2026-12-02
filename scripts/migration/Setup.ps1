param([string]$PrivateZip)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
if ($PrivateZip) { & (Join-Path $PSScriptRoot 'Restore-Private.ps1') -PrivateZip $PrivateZip }
if (!(Get-Command uv -ErrorAction SilentlyContinue)) { throw 'Install uv first: https://docs.astral.sh/uv/getting-started/installation/' }
if (!(Get-Command node -ErrorAction SilentlyContinue)) { throw 'Install Node.js 22 or newer first.' }
Push-Location $root
try {
    & uv sync --frozen --python 3.12
    if ($LASTEXITCODE) { throw 'Python dependency installation failed.' }
    Push-Location (Join-Path $root 'apps/web')
    try {
        if (Get-Command pnpm -ErrorAction SilentlyContinue) { & pnpm install --frozen-lockfile }
        else { & npx --yes pnpm@11.25.0 install --frozen-lockfile }
        if ($LASTEXITCODE) { throw 'Web dependency installation failed.' }
    } finally { Pop-Location }
} finally { Pop-Location }
Write-Host 'Dependencies ready. Run scripts/migration/Start.ps1 next.'
