param([Parameter(Mandatory=$true)][string]$PrivateZip)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
Add-Type -AssemblyName System.IO.Compression.FileSystem
$archive = [IO.Compression.ZipFile]::OpenRead((Resolve-Path -LiteralPath $PrivateZip).Path)
try {
    $allowed = @('.env', 'apps/web/.env.local', 'private-keys/permit-private.pem', 'private-keys/permit-public.pem')
    foreach ($entry in $archive.Entries) {
        $name = $entry.FullName.Replace('\', '/')
        if ($allowed -notcontains $name) { throw "Unexpected private archive entry: $name" }
    }
    foreach ($entry in $archive.Entries) {
        $target = Join-Path $root $entry.FullName
        if (Test-Path -LiteralPath $target) { throw "Configuration already exists; keep it or rename it before restoring: $($entry.FullName)" }
    }
    foreach ($entry in $archive.Entries) {
        $target = Join-Path $root $entry.FullName
        [IO.Directory]::CreateDirectory((Split-Path $target)) | Out-Null
        [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $target, $false)
    }
} finally { $archive.Dispose() }
Write-Host 'Private project configuration restored. No values were printed.'
