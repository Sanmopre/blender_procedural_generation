# Procedural Spanish buildings from Catastro → Blender Geometry Nodes → glTF

Progress log, approach, roadblocks and ideas. Newest notes are appended at the bottom.

## Goal (from task.txt)
Detailed Spanish-style buildings (windows, balconies, all kinds of detail) generated with
**Blender Geometry Nodes** from Spanish Catastro INSPIRE building footprints, exported as glTF
for a Godot project. Test region: a small part of Barajas (Madrid), ~10 buildings.
Looks matter more than optimization.

## Pipeline overview

```
raw catastro zip (INSPIRE GML, EPSG:25830)
   │  scripts/extract_catastro.py   streaming regex parse of the 2.6 GB Madrid zip, bbox filter
   ▼
data/barajas_center.json            buildings (use, year, dwellings) + building parts (floors, polygons)
   │  scripts/prep.py               clean polygons, classify every wall run, pick per-building style
   ▼
data/input.json                     parts (footprints + eave flags), facade segments, styles
   │  blender/build.py (run in Blender 5.3)
   │     - builds a mesh object with named attributes from input.json
   │     - builds materials (CC0 Poly Haven PBR textures)
   │     - builds the Geometry Nodes trees (all generation logic lives here)
   │     - applies the GN modifier, exports glTF
   ▼
out/barajas_buildings.glb  (+ out/barajas_buildings.blend for tweaking the node trees)
```

### What lives where
* **Python (outside GN)**: only data prep: reading GML, polygon cleanup, adjacency
  analysis (which wall faces the street / courtyard / a lower neighbour / a party wall),
  per-building style parameters derived from catastro *year of construction* and *use*.
  These become attributes on the input mesh.
* **Geometry Nodes**: everything geometric: massing extrusion, window/door/shop placement
  (bays per wall, floors), boolean window recesses, window/balcony/railing/blind/awning/
  grille/door/shop kit pieces, plinths, floor bands, cornices, parapets, pitched tile roofs
  with eaves, rooftop clutter, plants, UVs and materials.

## Data notes
* Region: Barajas old town, centre lat 40.4733 lon -3.5786 → UTM30 (450953, 4480452).
  `extract_catastro.py` pulls a 300 m box (166 buildings / 807 parts); `prep.py` keeps the
  13 buildings whose centroid is within 45 m.
* `buildingpart.gml` gives `numberOfFloorsAboveGround` per part; parts with 0 floors are
  patios / open areas. `building.gml` gives `currentUse`, construction year, dwellings.
* Catastro polygons have lots of near-duplicate / collinear vertices → cleaned (0.15 m, 4°).
* Only 14 of 807 polygons have holes; holes are currently ignored (filled). See ideas.

## Wall classification (prep.py)
For each footprint edge, sample every 0.25 m, probe 0.2 m outward and check which part
contains the probe:
* nothing / 0-floor part of another building → **street** facade (windows, doors, shops, plinth)
* 0-floor part of the same building → **courtyard** facade (windows, no shops)
* lower part of the same building → facade above the neighbour's height (windows)
* lower part of *another* building → blind **medianera** (party wall, no windows, parapet only)
* neighbour as tall or taller → hidden, nothing generated
Consecutive samples with the same class are merged into runs (= segments).
Edges mostly exposed are flagged as **eaves** for the pitched roof generator.

## Styles (by catastro year)
* < 1960: rendered plaster (white/cream/ochre/salmon), wooden frames (brown/green),
  floor bands, window surrounds, grilles (rejas) on ground windows, tiled roofs.
* 1960–1991: Madrid exposed brick (ladrillo visto), aluminium or brown frames, persianas,
  balconies, tiled or flat roofs.
* ≥ 1992: plaster or brick, white aluminium, more flat roofs (azoteas).
* retail/office use (or random for ≥3 floors) → ground floor shops with metal roller shutters.

## Assets (all CC0, Poly Haven)
Textures (2k): beige_wall_001, painted_plaster_wall, plastered_wall_02, large_red_bricks,
brick_wall_02, clay_roof_tiles, clay_roof_tiles_02, granite_wall, large_sandstone_blocks,
granite_tile, painted_metal_shutter, brown_planks_03, concrete_floor_02, patterned_paving.
Models (1k glTF): planter_box_01, planter_box_02, potted_plant_04, planter_pot_clay, shrub_sorrel_01.
Downloaded with `scripts/fetch_textures.py` / `scripts/fetch_models.py` (needs a User-Agent
header, Poly Haven API returns 403 otherwise).

## Log
* Extracted region, downloaded textures/models, wrote prep step.
* Wrote GN authoring DSL (`blender/gn.py`), materials, kit pieces, main tree, build/render scripts.
* First full build: 13 buildings, ~0.75 M faces, GLB ~170 MB (2k textures + realized plant models).

## Geometry Nodes design (blender/main_tree.py, blender/kits.py)
Inputs: `SB_Footprints` (one n-gon per building part; face attrs `height, roof, bid, wallmat`,
corner attr `eave` = edge i→i+1 is an eave) and `SB_Segments` (one loose edge per exposed
facade run, point attrs with run geometry + the building's style parameters).
One object per building (`B_<catastro ref>`), all sharing the node group `SB_Generate`, filtered
by the `Building ID` modifier input (−1 = everything).

1. **Massing**: footprint faces shrunk 0.01 % (so touching parts never share vertices),
   extruded by `height`, capped (extrude leaves the bottom open), merged → closed solids.
2. **Facade runs → points**: Mesh-to-Points (edges) gives one point per run; *Duplicate
   Elements* by bay count (`floor((L-0.4)/bay_w)`) and again by floor count. Position =
   start + dir·(bay+0.5)·L/n + floor height; rotation = atan2(dir) (local +Y = outward).
3. **Element type per bay/floor** (random IDs are column-consistent so balconies stack
   vertically like real facades): ground floor → portal door (one random bay per run),
   shop (shops style), grille window (rejas) or window; upper floors → balcony (column
   probability) or window. Window surround variants for plaster styles.
4. **Kits** (`K_*` node groups, built from boxes / mesh lines / curve rings): casement
   windows with blind guides and stone sill, balcony doors with stone slab, mouldings,
   brackets (ménsulas), wrought-iron railing with balusters + ring band, projecting
   grilles, panelled wooden portal with granite surround, keystone and step, shop front
   with roller-shutter box and sign, metal roller shutter, persiana blinds (scaled per
   instance = random lowering), striped awnings (toldos), split AC units, rooftop water
   tanks/AC/antennas/dish, chimneys, stair housings (casetones).
5. **Wall strips** (unit cubes instanced along runs): granite plinth (zócalo), floor bands
   (impostas), shop fascia band, 3-step cornice (flat roofs) or frieze (pitched), parapet +
   coping on flat roofs, sidewalks + curbs with disc caps for rounded corners.
6. **Booleans (Manifold solver)**: Union(massing, plinth, bands, cornices) − cutters
   (one box per opening, reveal 18–26 cm). Strips/cutters are passed as *instances* so each
   is a separate boolean operand (realized overlapping boxes would be one self-intersecting
   operand).
7. **Pitched roofs**: For-Each-Element zone over pitched part faces; inside, a Repeat zone
   over the face corners intersects a starting box with one half-space per edge: a vertical
   plane (pushed out 0.45 m on eave edges = overhang) and on eave edges the 24° slope plane.
   Non-eave edges (party walls) stay vertical → gables/shed roofs where buildings touch,
   hips where free. Convex footprints only (prep falls back to flat roofs otherwise).
8. **Flat roofs**: terracotta tiles (baldosín) + Poisson-distributed clutter kept 1.3 m away
   from the parapet (Geometry Proximity to footprint edges).
9. **UVs**: final pass `SB_PlanarUV`: per face planar projection (T = Z×N, B = N×T) in
   metres divided by a per-material texture size (Material Selection → `uvs`).
10. Plants: CC0 Poly Haven planters instanced from a collection onto balconies.

## Roadblocks hit (and fixes)
* Poly Haven API → HTTP 403 without a User-Agent. Added one.
* Blender 5.3 GN modifier inputs are no longer ID properties (`mod["Socket_1"]` fails);
  use `mod.properties.inputs.<identifier>.value = ...`.
* "Cannot evaluate node group": my DSL cached Separate-XYZ nodes by Python `id()` of the
  socket wrapper; ids get reused, so a field from inside the For-Each zone got linked
  outside it. Cache keyed by (node name, socket identifier) now.
* **Manifold boolean scrambles material slots** (brick walls came out as plaster, plinths
  as wall). Fix: store a `mid` (material id) face attribute on every boolean operand and
  re-assign materials from it after the boolean.
* **Multi-input link order is not reliable** (Geometry-to-Instance + Pick Instance):
  windows got door cutters, balconies got window kits. Replaced every Pick Instance with an
  order-independent `pick_instance` (one Instance on Points per variant, selection
  `index == k`).
* First camera positions were inside buildings → cameras are now generated from data
  (across the street from the longest facades, pushed back until outside all footprints).
* Second pass of detail: shop-sign lettering (GN *String to Curves*, random Spanish shop
  names), zinc drainpipes, wrought-iron wall lanterns, garage doors with a *VADO PERMANENTE*
  plate, open louvred wooden shutters (contraventanas) on older plaster buildings,
  terracotta-tile or grey waterproofed azoteas, medianera material on blank party walls,
  ridge/hip caps (cumbreras) on tiled roofs, corner-aware sidewalks.
* Second test region (`barajas_oldtown`, mostly pre-1940 houses) to check that the generator
  generalises: hip roofs, shutters, corner shops all came out right with no code changes.
* Verified the exported GLB by re-importing it into an empty Blender scene and rendering it
  (`blender/verify_glb.py`): 14 objects, 42 materials, UVs, normal maps and the catastro
  metadata survive the export.

More roadblocks:
* Extrude Mesh *Offset* is an implicit normal field: an unlinked default value is ignored
  (letters were extruded 1 m). Always link a vector node.
* Patch scripts written with Python's default Windows encoding (cp1252) broke the
  accented shop names → files are read/written as UTF-8 explicitly.
* Nishita sky with its sun disc + a sun lamp = double sun, overexposed ground in previews.
  Sky sun disc disabled, lamp provides direct light.
* Disc caps for sidewalk corners gave blobby scalloped sidewalks; replaced by prep-computed
  per-end extensions only at convex street corners (right turn between consecutive runs).
* Fixed street cameras sometimes ended up behind/inside other geometry → each candidate
  camera is validated with a scene ray cast (first hit must be the target building).

## Revision 2 (user feedback): roof ACs removed, exterior services added
* Roofs no longer get AC units or water tanks (they read as clutter); roof props are now only
  TV antennas, plus the stair houses. Facade AC units under windows are unchanged.
* Exterior services, all in GN (`main_tree.py`, "exterior services" block):
  * **Gas risers** (yellow *montante de gas*) on ~40 % of street runs on buildings with 2+ floors:
    a meter cabinet at the base, a riser near the end of the run, and on every upper floor a
    branch that runs back along the facade and enters the wall (instances on the per-floor points).
  * **Facade cables** (telephone/power) clipped just under the first-floor band, sometimes doubled
    or with a second run under the cornice. They have grey junction boxes, and some boxes have a
    vertical drop to a meter box. Selection is per building (75 %) and per run (80 %).
  * **Cables across the street**: from about 30 % of street runs, a ray cast from the facade
    (against an extruded copy of *all* footprints) finds the facing building. Each run gets one or
    two sagging cables (parabolic sag). Built as duplicated points → Points to Curves → Curve to Mesh.
* Main block: ≈820 k faces (+6 k).

## How to run
```powershell
.\run.ps1                                                   # Barajas test block (13 buildings)
.\run.ps1 -OffsetX 90 -OffsetY -80 -Radius 40 -Name barajas_oldtown
.\run.ps1 -NoRender                                         # skip the Cycles previews
```
Steps inside: `scripts/extract_catastro.py` (only if `data/barajas_center.json` is missing;
takes ~1–2 min streaming the 2.6 GB Madrid zip) → `scripts/prep.py` → Blender
`blender/build.py` (≈25 s to build + export, ≈1 min more for previews).

## Outputs (out/)
* `barajas_buildings.glb` – main deliverable: 13 buildings + ground, one mesh per building
  named `B_<catastro ref>`, ~0.8 M faces, ~195 MB (2k textures embedded, no optimisation).
* `barajas_oldtown.glb` – second test region (9 buildings).
* `*.blend` – scene with the node groups (`SB_Generate`, `SB_PlanarUV`, all `K_*` kits);
  open it and tweak node values, every building updates live.
* `*_overview.png`, `*_top_ne.png`, `*_street_N.png` – Cycles previews; `glbcheck_*.png` –
  renders of the re-imported GLB.

## Godot notes
* glTF is Y-up, metres. Local origin = region centre; each object carries
  `origin_utm_epsg25830` (and `catastro_ref/year/use`) in glTF *extras* → in Godot they
  appear as node metadata, so you can place the block in your tileset coordinates
  (x_utm = origin_x + local_x, y_utm = origin_y − local_z after the Y-up conversion).
* Materials are plain metallic-roughness PBR (base colour × factor, roughness texture,
  OpenGL normal maps) – they import as StandardMaterial3D without changes.
* Glass is opaque, dark and reflective (no transmission) – cheap and reads well.
* Lamp glass has a weak emission so lanterns read at night.
* Ground plane is only for previews (`Ground` object) – drop it in Godot if your terrain
  already exists. Buildings are built at z = 0 (no terrain draping yet, see ideas).

## Known limitations
* Polygon holes (14/807 polygons in the box) are filled; courtyards inside a single part
  are lost (courtyards made of separate 0-floor parts work).
* Pitched roofs only on convex parts with ≤ 8 vertices; other parts get flat roofs.
* Facade runs come from cleaned catastro edges; very short runs (< 1.7 m) get no windows.
* Parts of neighbouring buildings outside the selection are treated as present (their
  walls are not generated, so party walls show as medianeras) – correct for a full city run.
* Floor heights are generic (3.3 / 3.9 m ground floor, 2.95 m upper floors); catastro has
  no heights.
* GLB is big: 2k textures + realized geometry (plants are realized per instance).

## Ideas / next steps
* **Terrain**: sample `norm/dem_orthometric.tif` at each building's footprint and lift
  it (store base z per part in prep; the plinth then follows the slope).
* **Godot optimisation** when needed: export plants/kits as GN instances
  (`export_gn_mesh`) → MultiMesh, 1k textures / KTX2, merge per tile, LODs (drop
  balusters/rings/blinds beyond ~150 m), atlas the flat-colour materials.
* Use `cat_dwellings` / `cat_units` to estimate bay widths and number of doors.
* Read OSM `building:levels`, `roof:shape`, shop tags (OSM shop names → sign text).
* Miradores (glazed bay windows), corner chamfers (chaflanes) in Ensanche-style blocks,
  roof terraces with pergolas, solar panels on newer roofs, graffiti decals on medianeras.
* Straight-skeleton roofs for concave footprints (bpypolyskel-like) instead of the flat
  fallback.
* Run per catastro tile in batch to fill the whole Barajas tileset database.
