# Full pipeline: catastro zip -> region json -> GN buildings -> GLB (+ preview renders)
# Usage:  .\run.ps1                       (Barajas test block)
#         .\run.ps1 -OffsetX 90 -OffsetY -80 -Name barajas_oldtown -Radius 40
param(
    [string]$Zip = "C:\Repos\spain_tileset_generator\ws\barajas\raw\catastro\28900.zip",
    [double]$CenterX = 450953, [double]$CenterY = 4480452,   # EPSG:25830 (Barajas old town)
    [double]$ExtractHalf = 150,                              # half size of the extraction box (m)
    [double]$Radius = 45,                                    # buildings whose centroid is within this radius
    [double]$OffsetX = 0, [double]$OffsetY = 0,              # shift of the selection centre inside the box
    [string]$Name = "barajas_buildings",
    [switch]$NoRender,
    [string]$Blender = "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force data, out | Out-Null

if (-not (Test-Path data\barajas_center.json)) {
    python scripts\extract_catastro.py $Zip $CenterX $CenterY $ExtractHalf data\barajas_center.json
}
python scripts\prep.py data\barajas_center.json $Radius "data\input_$Name.json" $OffsetX $OffsetY

$bargs = @("-b", "--factory-startup", "--python", "blender\build.py", "--", "data\input_$Name.json", "out\$Name")
if (-not $NoRender) { $bargs += "--render" }
& $Blender @bargs
