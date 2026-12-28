# Prepares the Huelva demo project: copies the generated city + the import script into it, builds
# the surroundings (backdrop) and optionally runs Godot's first import headless.
#
#   .\setup.ps1                                     # copy + backdrop
#   .\setup.ps1 -Godot C:\path\Godot_v4.7.2-stable_win64.exe   # ... and import (takes a few minutes)
#
# Needs: out\huelva_centro.glb (from ..\..\run.ps1 -Region huelva ...), the project venv (.venv)
# and the Huelva workspace (Catastro zip, DEM, orthophoto, OSM pbf).
param(
    [string]$Ws = "C:\Repos\spain_tileset_generator\ws\huelva",
    [string]$Godot = "",
    [double]$X = 149611,
    [double]$Y = 4130680,
    [int]$CityHalf = 2000,       # extruded Catastro buildings around the site, half size (m)
    [int]$Half = 4000,           # terrain / ortho extent, half size (m)
    [switch]$SkipBackdrop
)
$ErrorActionPreference = "Stop"
$proj = $PSScriptRoot
$root = (Resolve-Path "$proj\..\..").Path
$py = "$root\.venv\Scripts\python.exe"

Write-Host "== city GLB + import script"
$glb = "$root\out\huelva_centro.glb"
if (-not (Test-Path $glb)) { throw "missing $glb - build it first: .\run.ps1 -Region huelva -Radius 100 -ExtractHalf 250 -OsmHalf 400" }
New-Item -ItemType Directory -Force "$proj\city", "$proj\import", "$proj\backdrop" | Out-Null
Copy-Item $glb "$proj\city\huelva_centro.glb" -Force
if (Test-Path "$root\out\textures") { Copy-Item "$root\out\textures" "$proj\city" -Recurse -Force }
& $py -I "$root\scripts\share_textures.py" "$proj\city\huelva_centro.glb" --prune --godot
if ($LASTEXITCODE) { throw "share_textures failed" }
Copy-Item "$root\godot\procedural_buildings_import.gd" "$proj\import\procedural_buildings_import.gd" -Force

if (-not $SkipBackdrop) {
    Write-Host "== backdrop: Catastro buildings within $CityHalf m"
    $cat = Join-Path $env:TEMP "huelva_backdrop_catastro.json"
    & $py -I "$root\scripts\extract_catastro.py" "$Ws\raw\catastro\21900.zip" $X $Y $CityHalf $cat
    if ($LASTEXITCODE) { throw "extract_catastro failed" }
    Write-Host "== backdrop: terrain, water, city chunks, ortho texture"
    & $py -I "$root\scripts\make_backdrop.py" "$root\data\site_input_huelva_centro.json" $cat `
        "$Ws\norm\dem_orthometric.tif" "$Ws\norm\ortho.tif" "$proj\backdrop" `
        --half $Half --pbf "$Ws\raw\osm\andalucia-latest.osm.pbf"
    if ($LASTEXITCODE) { throw "make_backdrop failed" }
}

if ($Godot) {
    # not --headless: the import script builds MultiMeshes, which the headless dummy renderer drops
    Write-Host "== Godot import (opens a window for a minute; the 130 MB city takes ~1 min)"
    & $Godot --path $proj --import
}
Write-Host "done. Open $proj\project.godot in Godot 4.7 and press F5."
