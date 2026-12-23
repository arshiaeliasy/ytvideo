# Build one video end to end, then verify it by measurement.
#
#   .\build.ps1 -Content content\earth_stops.json -Slug earth_stops
#
# Stages: narration (edge-tts + real sentence timings) -> cards + motif layers (Pillow)
# -> acting loops (Pillow rig) -> two-pass compose (Ken Burns, turning motifs, the acting
# character, captions, progress bar, fades) -> verify (decode, motion, poses, audio).
# Everything lands under build_<Slug>\ except the mp4, which lands in the project root.
param(
    [Parameter(Mandatory = $true)][string]$Content,
    [Parameter(Mandatory = $true)][string]$Slug,
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
$Root = $PSScriptRoot
$Py = 'python'

if (-not (Test-Path $Py)) { throw "python not found at $Py" }

$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONPATH = Join-Path $Root 'libs'

$ContentPath = (Resolve-Path $Content).Path
$Build = Join-Path $Root "build_$Slug"
$Frames = Join-Path $Build 'frames'
$Out = Join-Path $Root "$Slug`_fa.mp4"

New-Item -ItemType Directory -Force -Path $Build, $Frames | Out-Null

Write-Host "`n== 1/6 narration ==" -ForegroundColor Cyan
& $Py (Join-Path $Root 'tools\tts_all.py') $ContentPath $Build
if ($LASTEXITCODE -ne 0) { throw 'tts_all failed' }

Write-Host "`n== 2/6 acting loops ==" -ForegroundColor Cyan
# One continuous performance over the whole runtime, sliced per scene on the global 60fps
# clock. The arithmetic continuity probe runs BEFORE the render because it costs a second
# and a jump would otherwise only show up after four minutes of drawing.
& $Py (Join-Path $Root 'tools\probe_continuity.py') $ContentPath $Build
if ($LASTEXITCODE -ne 0) { throw 'the pose has a discontinuity at a scene boundary' }
& $Py (Join-Path $Root 'tools\character.py') $ContentPath $Build
if ($LASTEXITCODE -ne 0) { throw 'character failed' }
& $Py (Join-Path $Root 'tools\check_character.py') $ContentPath
if ($LASTEXITCODE -ne 0) { throw 'character geometry or continuity is out of bounds' }

Write-Host "`n== 3/6 cards + motif layers ==" -ForegroundColor Cyan
& $Py (Join-Path $Root 'tools\cards.py') $ContentPath $Frames
if ($LASTEXITCODE -ne 0) { throw 'cards failed' }

Write-Host "`n== 4/6 layout check ==" -ForegroundColor Cyan
& $Py (Join-Path $Root 'tools\check_layout.py') $ContentPath $Frames
if ($LASTEXITCODE -ne 0) { Write-Warning 'card layout reported problems; continuing anyway' }

Write-Host "`n== 5/6 compose ==" -ForegroundColor Cyan
$composeArgs = @((Join-Path $Root 'tools\compose.py'), $ContentPath, $Build, $Out)
if ($Force) { $composeArgs += '--force' }
& $Py @composeArgs
if ($LASTEXITCODE -ne 0) { throw 'compose failed' }

Write-Host "`n== 6/6 verify ==" -ForegroundColor Cyan
& $Py (Join-Path $Root 'tools\verify_video.py') $Out

Write-Host "`nDone -> $Out" -ForegroundColor Green
