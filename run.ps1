# Full pipeline: assets -> catastro + OSM + DEM -> region json (+ street furniture plan) -> GN buildings (3 LODs),
# terrain/streets, instanced props -> GLB with WebP textures (+ preview renders)
# Usage:  .\run.ps1                       (Barajas test block)
#         .\run.ps1 -OffsetX 90 -OffsetY -80 -Name barajas_oldtown -Radius 40
# The OSM / site steps use the project venv:  python -m venv .venv; .venv\Scripts\pip install -r requirements.txt
param(
    [string]$Ws = "C:\Repos\spain_tileset_generator\ws\barajas",
    [double]$CenterX = 450953, [double]$CenterY = 4480452,   # EPSG:25830 (Barajas old town)
    [double]$ExtractHalf = 150,                              # half size of the catastro extraction box (m)
    [double]$OsmHalf = 260,                                  # half size of the OSM extraction box (m)
    [double]$Radius = 45,                                    # buildings whose centroid is within this radius
    [double]$OffsetX = 0, [double]$OffsetY = 0,              # shift of the selection centre inside the box
    [string]$Name = "barajas_buildings",
    [switch]$NoRender,
    [switch]$NoSite,                                         # skip terrain / streets (flat ground plane)
    [string]$Blender = "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force data, out | Out-Null
$Py = ".venv\Scripts\python.exe"

# third-party CC0 assets (Poly Haven) listed in assets/manifest.json -> textures/, models/, CREDITS.md
& $Py -I scripts\assets.py
# derived textures: foliage atlases, traffic signs, 1k texture copies (skips what exists; -Force to redo)
& $Py -I scripts\make_textures.py

if (-not (Test-Path data\barajas_center.json)) {
    python scripts\extract_catastro.py "$Ws\raw\catastro\28900.zip" $CenterX $CenterY $ExtractHalf data\barajas_center.json
}
if (-not (Test-Path data\osm_barajas.json)) {
    & $Py scripts\extract_osm.py "$Ws\raw\osm\madrid-latest.osm.pbf" $CenterX $CenterY $OsmHalf data\osm_barajas.json
}
python scripts\prep.py data\barajas_center.json $Radius "data\input_$Name.json" $OffsetX $OffsetY --osm data\osm_barajas.json
if (-not $NoSite) {
    & $Py scripts\prep_site.py "data\input_$Name.json" data\barajas_center.json data\osm_barajas.json `
        "$Ws\norm\dem_orthometric.tif" "data\site_input_$Name.json"
} elseif (Test-Path "data\site_input_$Name.json") {
    Remove-Item "data\site_input_$Name.json"
}

$bargs = @("-b", "--factory-startup", "--python", "blender\build.py", "--", "data\input_$Name.json", "out\$Name")
if (-not $NoRender) { $bargs += "--render" }
& $Blender @bargs
