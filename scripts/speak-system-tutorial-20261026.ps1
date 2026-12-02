$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$root = Join-Path $PSScriptRoot '../docs/tutorials/system-walkthrough-20261026/audio'
$chunks = Get-Content -LiteralPath (Join-Path $root 'script.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voice.SelectVoice('Microsoft Huihui Desktop')
$voice.Rate = 0
try {
    foreach ($chunk in $chunks) {
        $file = Join-Path $root ($chunk.id + '.wav')
        if (Test-Path -LiteralPath $file) { continue }
        $voice.SetOutputToWaveFile($file)
        $voice.Speak($chunk.text)
        $voice.SetOutputToNull()
        Write-Output $chunk.id
    }
} finally { $voice.Dispose() }
