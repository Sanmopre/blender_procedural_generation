# Huelva – procedural city demo (Godot 4.8)

A small Godot 4.8 project for flying a free camera around the **generated centre of Huelva**: the
GLB that this repository builds from Catastro, OpenStreetMap and the IGN terrain with Blender
Geometry Nodes (`out/huelva_centro.glb`, see `../../docs/design-notes.md`).

It exists to see the pipeline's output where it will be used: imported by the repository's import
script (`godot/procedural_buildings_import.gd`), with its LOD levels and its MultiMesh-merged
facade kits, lit by a real-time sun, in context.

## What's in it

| | |
|---|---|
| **City** | `city/huelva_centro.glb`: the detailed buildings around Plaza de las Monjas (283 × 275 m) with facades, balconies, blinds, shops, trees, street lamps and furniture. It's imported with `import/procedural_buildings_import.gd`, a copy of `godot/procedural_buildings_import.gd`. The script sets visibility ranges for every `_LOD<n>` and merges repeated pieces into MultiMeshes. |
| **Surroundings** | `backdrop/` is made by `scripts/make_backdrop.py`. The terrain is the 8 × 8 km DEM (MDT05), 4 m near the centre down to 64 m at the edge, with a far ring to the horizon. The PNOA orthophoto (1 m) is its texture. The Odiel/Tinto estuary and the ponds come from OSM water areas as a water plane. About 26,500 Catastro building parts within 2 km are extruded to their floor count, with procedural windows and orthophoto roofs. |
| **Lighting** | The sun follows its real position for Huelva (37.26 N, mid June) at any hour. The sky is a custom shader with gradient, sun glow, two cloud layers, stars and moon. Shadows are 4-split PSSM with soft PCSS. Effects: SSAO, SSIL, SSR, volumetric and height fog, glow, ACES tonemapping. FSR2 at native resolution serves as temporal anti-aliasing, so the image stays stable while the camera moves. At night, lights come on at the street lamps, the lamp glass glows and windows across the city light up. |
| **Camera** | Free fly with smoothed motion and 6 bookmarks with animated flights. There's no on-screen UI: the window shows only the scene. |

## Setup

The city GLB, the backdrop and the copied import script are generated, not committed. Build them once:

```powershell
# 1. the city (from the repository root), if out\huelva_centro.glb doesn't exist yet
.\run.ps1 -Region huelva -Radius 100 -ExtractHalf 250 -OsmHalf 400

# 2. the demo's files + first import (from this folder)
.\setup.ps1 -Godot C:\path\to\Godot_v4.8-stable_win64.exe
```

`setup.ps1` does three things:
1. It copies the city GLB and the import script into the project.
2. It extracts the Catastro buildings within 2 km and runs `make_backdrop.py`, which takes about 1 minute. This needs the Huelva workspace (`-Ws`, default `C:\Repos\spain_tileset_generator\ws\huelva`) and the project venv.
3. It runs Godot's first import.

Then open `project.godot` in Godot 4.8 and press **F5**.

> **Keep Generate LODs off for the city.** This is already set in `city/huelva_centro.glb.import`, along with the import script. Godot's automatic mesh LOD would decimate the building meshes on its own: it tears holes in walls and makes textures swim as the camera moves. The GLB already has its own LOD levels.
>
> **Import with a real renderer, never `--headless`.** Godot's headless dummy renderer doesn't keep MultiMesh transforms, so every merged window, tree and lamp would land at the origin. `setup.ps1` imports with a window for that reason. The import script itself detects `--headless` and then leaves the pieces as plain MeshInstance3D nodes. If you import from the editor, nothing special is needed.

## Controls

| Key | |
|---|---|
| Right mouse (hold) / Tab (toggle) | look around |
| W A S D | move |
| Q / E (or Ctrl / Space) | down / up |
| Shift / Alt | 4× faster / 4× slower |
| Mouse wheel | base speed |
| 1 – 6 | fly to Plaza de las Monjas · Calle Arquitecto Pérez Carasa · over the rooftops · old town from above · Huelva and the Odiel · sunset over the estuary |
| ← / → (Shift: faster) | change the hour |
| P | let time run (0.5 h per second) |
| C | cloud cover (0 – 80 %) |
| F2 | quality: Ultra (default: SDFGI, full-resolution SSAO/SSIL, 16k sun shadows, lamp shadows) → Fast (FXAA, no screen-space effects) → High |
| F11 | fullscreen |
| F12 | screenshot to `user://screenshots` |
| Esc | release the mouse |

## Files

```
project.godot          Forward+, FSR2 at scale 1.0 (temporal AA), ultra settings: 16k 32-bit sun shadows,
                       ultra soft shadows, full-res SSAO/SSIL (ultra), SSR high, 16x anisotropic
main.tscn              Main (main.gd) > WorldEnvironment, Sun, Moon, City, Backdrop, Camera, Controls
scripts/main.gd        environment, sun/moon from the clock, backdrop materials, night lights,
                       quality presets, bookmarks, screenshot tour   (@tool: same look in the editor)
scripts/free_camera.gd free-fly camera, bookmark flights
scripts/controls.gd    time / clouds / quality / fullscreen / screenshot keys (draws nothing)
shaders/sky.gdshader   sky, sun, moon, stars, clouds
shaders/terrain.gdshader   orthophoto on the DEM; far ring fades to a plain land colour
shaders/city.gdshader  extruded buildings + the GLB's plain context blocks: procedural facades
shaders/water.gdshader estuary water
setup.ps1              builds city/, backdrop/, import/ (all git-ignored) and imports
city/  backdrop/  import/   generated (only the .import presets are versioned)
```

### Screenshot tour

`godot --path . -- --tour=C:/some/folder` flies through the bookmarks at several hours. It saves one
PNG per stop, prints fps, draw calls and primitives for each, then quits. This is how the project
was checked. `godot --path . -- --flicker=C:/some/folder` saves frame pairs with the camera moved
1 cm, to spot z-fighting or noisy effects. `-- --shot=x,y,z,tx,ty,tz,hour,C:/file.png` (repeatable)
saves single views. `godot --path . -- --fly=C:/some/folder` moves the camera
with a constant velocity along three paths that cross the 70 m / 260 m LOD thresholds of many buildings
and saves every 3rd frame (half size), to catch pop-in, LOD gaps or see-through buildings in motion.

## Performance

These figures were measured on an RTX 2080 Ti at 1600 × 900, vsync on:
- Ultra (default): 35–45 fps while flying over the old town;
- High: most views run at 44–61 fps; the plaza under its trees runs at about 38 fps;
- the densest views reach about 7,000 draw calls (shadow passes included) and 9–14 M primitives.

The detailed block's LOD ranges are set by the import script: building kits switch at 70/260 m, trees at 45/170/900 m, and far levels don't cast shadows. The backdrop is 0.8 M triangles in 59 city chunks plus 3 terrain levels. Use **F2** (Ultra → Fast → High) on weaker GPUs.

## Credits

- **Buildings:** Dirección General del Catastro.
- **Streets and water:** © OpenStreetMap contributors (ODbL).
- **Orthophoto and terrain:** PNOA and MDT05 © Instituto Geográfico Nacional / CNIG (CC BY 4.0).
- **Textures and models in the city GLB:** see `../../CREDITS.md` (Poly Haven, CC0).
