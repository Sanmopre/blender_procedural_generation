# Full pipeline: assets -> catastro + OSM + DEM -> region json (+ street furniture plan) -> GN buildings (3 LODs),
# terrain/streets, instanced props -> GLB with WebP textures (+ preview renders)
# Usage:  .\run.ps1                       (Barajas test block)
#         .\run.ps1 -OffsetX 90 -OffsetY -80 -Name barajas_oldtown -Radius 40
#         .\run.ps1 -Region huelva -Radius 100 -ExtractHalf 250 -OsmHalf 400   (Huelva centre, 48 buildings)
# The OSM / site steps use the project venv:  python -m venv .venv; .venv\Scripts\pip install -r requirements.txt
param(
    [ValidateSet("barajas", "huelva")] [string]$Region = "barajas",
    [string]$Ws = "",                                        # default: the region's tileset workspace
    [double]$CenterX = 0, [double]$CenterY = 0,              # EPSG:25830; default: the region preset
    [double]$ExtractHalf = 150,                              # half size of the catastro extraction box (m)
    [double]$OsmHalf = 260,                                  # half size of the OSM extraction box (m)
    [double]$Radius = 45,                                    # buildings whose centroid is within this radius
    [double]$OffsetX = 0, [double]$OffsetY = 0,              # shift of the selection centre inside the box
    [string]$Name = "",
    [switch]$NoRender,
    [switch]$NoSite,                                         # skip terrain / streets (flat ground plane)
    [string]$Blender = "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
)
$ErrorActionPreference = "Stop"
# region presets: workspace, catastro municipality zip, OSM extract, centre (EPSG:25830)
$Presets = @{
    barajas = @{ Ws = "C:\Repos\spain_tileset_generator\ws\barajas"; Zip = "28900.zip"; Pbf = "madrid-latest.osm.pbf";
                 X = 450953; Y = 4480452; Name = "barajas_buildings" }
    huelva  = @{ Ws = "C:\Repos\spain_tileset_generator\ws\huelva"; Zip = "21900.zip"; Pbf = "andalucia-latest.osm.pbf";
                 X = 149611; Y = 4130680; Name = "huelva_centro" }    # Plaza de las Monjas / Constitucion
}
$P = $Presets[$Region]
if (-not $Ws) { $Ws = $P.Ws }
if ($CenterX -eq 0) { $CenterX = $P.X; $CenterY = $P.Y }
if (-not $Name) { $Name = $P.Name }
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force data, out | Out-Null
$Py = ".venv\Scripts\python.exe"

# "Stop" above is only for PowerShell's own errors: a program that fails must be asked
function Step([string]$Program, [string[]]$Arguments) {
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program $($Arguments -join ' ') stopped with exit code $LASTEXITCODE" }
}

# third-party CC0 assets (Poly Haven) listed in assets/manifest.json -> textures/, models/, CREDITS.md
Step $Py scripts\assets.py
# derived textures: foliage atlases, traffic signs, 1k texture copies (skips what exists; -Force to redo)
Step $Py scripts\make_textures.py

$Cat = "data\$($Region)_center.json"; $Osm = "data\osm_$Region.json"
if (-not (Test-Path $Cat)) {      # (catastro of other UTM zones, e.g. Huelva EPSG:25829, is reprojected to 25830)
    Step $Py scripts\extract_catastro.py, "$Ws\raw\catastro\$($P.Zip)", $CenterX, $CenterY, $ExtractHalf, $Cat
}
if (-not (Test-Path $Osm)) {
    Step $Py scripts\extract_osm.py, "$Ws\raw\osm\$($P.Pbf)", $CenterX, $CenterY, $OsmHalf, $Osm
}
Step $Py scripts\prep.py, $Cat, $Radius, "data\input_$Name.json", $OffsetX, $OffsetY, "--osm", $Osm
if (-not $NoSite) {
    Step $Py scripts\prep_site.py, "data\input_$Name.json", $Cat, $Osm, `
        "$Ws\norm\dem_orthometric.tif", "data\site_input_$Name.json"
} elseif (Test-Path "data\site_input_$Name.json") {
    Remove-Item "data\site_input_$Name.json"
}

$bargs = @("-b", "--factory-startup", "--python-exit-code", "1", "--python", "blender\build.py", "--", "data\input_$Name.json", "out\$Name")
if (-not $NoRender) { $bargs += "--render" }
Step $Blender $bargs
