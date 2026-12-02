#requires -Version 7.0
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
$repo = Split-Path -Parent $PSScriptRoot
$root = Join-Path $repo 'docs/deliverables/copilot-20261019'
$zip = Join-Path $repo 'outputs/copilot-delivery-20261019/办公Agent设计文档与三案视频.zip'
$files = @(Get-ChildItem -LiteralPath $root -File | Where-Object {
    $_.Name -eq 'index.html' -or $_.Name -eq 'README.md' -or $_.Name -eq 'validation.json' -or $_.Name -match '^0[1-6]-.*\.(md|html)$'
})
$files += Get-ChildItem -LiteralPath (Join-Path $root 'pdf') -File -Filter '*.pdf'
$files += Get-ChildItem -LiteralPath (Join-Path $root 'media/videos') -File -Filter '*.mp4'
$files += Get-ChildItem -LiteralPath (Join-Path $root 'media/posters') -File -Filter 'case-*.png'
$files += Get-Item -LiteralPath (Join-Path $root 'media/narration/讲解词.md')
$archive = [System.IO.Compression.ZipFile]::Open($zip, [System.IO.Compression.ZipArchiveMode]::Create)
try {
    foreach ($file in $files) {
        $relative = [System.IO.Path]::GetRelativePath($root, $file.FullName).Replace('\','/')
        if ($relative.StartsWith('..')) { throw 'Unexpected external file' }
        [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($archive, $file.FullName, $relative, [System.IO.Compression.CompressionLevel]::Optimal) | Out-Null
    }
} finally { $archive.Dispose() }
Get-Item -LiteralPath $zip | Select-Object FullName,Length
Get-FileHash -LiteralPath $zip
