$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$root = Join-Path $PSScriptRoot '../docs/deliverables/copilot-20261019/media/narration'
$scenes = Get-Content -LiteralPath (Join-Path $root 'script.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voice.SelectVoice('Microsoft Huihui Desktop')
$voice.Rate = 1
try {
    foreach ($scene in $scenes) {
        $voice.SetOutputToWaveFile((Join-Path $root ($scene.id + '.wav')))
        $voice.Speak($scene.narration)
        $voice.SetOutputToNull()
        Write-Output $scene.id
    }
} finally { $voice.Dispose() }
