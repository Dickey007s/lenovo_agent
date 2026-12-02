param([Parameter(Mandatory=$true)][string]$PresentationPath,[Parameter(Mandatory=$true)][string]$OutputDirectory)
$ErrorActionPreference = 'Stop'
$app = New-Object -ComObject PowerPoint.Application
$app.Visible = [Microsoft.Office.Core.MsoTriState]::msoFalse
$presentation = $app.Presentations.Open((Resolve-Path $PresentationPath).Path, [Microsoft.Office.Core.MsoTriState]::msoTrue, [Microsoft.Office.Core.MsoTriState]::msoFalse, [Microsoft.Office.Core.MsoTriState]::msoFalse)
New-Item -ItemType Directory -Force $OutputDirectory | Out-Null
for ($i=1; $i -le $presentation.Slides.Count; $i++) {
    $presentation.Slides.Item($i).Export((Join-Path $OutputDirectory ("slide-{0:D2}.png" -f $i)), 'PNG', 1920, 1080)
}
$presentation.Close()
$app.Quit()
