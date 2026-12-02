$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$destination = Join-Path $root "outputs/archives/unified-ui-$stamp"
New-Item -ItemType Directory -Path $destination -Force | Out-Null
$paths = @('apps/web/app', 'apps/web/e2e', 'services/api/app', 'packages/contracts', 'docs/decisions', 'docs/scenarios', 'docs/contracts', 'docs/sources', 'docs/evidence', 'README.md', 'AGENTS.md', 'apps/web/package.json', 'apps/web/playwright.integration.config.ts')
$manifest = @()
foreach ($relative in $paths) {
  $source = Join-Path $root $relative
  if (!(Test-Path -LiteralPath $source)) { continue }
  $target = Join-Path $destination $relative
  New-Item -ItemType Directory -Path (Split-Path $target) -Force | Out-Null
  Copy-Item -LiteralPath $source -Destination $target -Recurse
  $manifest += $relative
}
git -C $root diff --binary --output="$destination/tracked-changes.patch"
git -C $root status --short | Set-Content -LiteralPath "$destination/git-status.txt" -Encoding utf8
git -C $root rev-parse HEAD | Set-Content -LiteralPath "$destination/head.txt" -Encoding ascii
@{ created_at = (Get-Date -Format o); included = $manifest; scope = 'Working-tree source baseline, not a complete repository backup. Excludes environment secrets, dependencies, generated outputs, datasets and .git.' } | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath "$destination/manifest.json" -Encoding utf8
Write-Output $destination
