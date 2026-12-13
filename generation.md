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

## Assets (all CC0, Poly Haven) and credits
`assets/manifest.json` is the single list of third-party assets (textures, models, model texture
maps), each with what it is used for. `scripts/assets.py` downloads what is missing (generic
User-Agent, the Poly Haven API returns 403 without one), asks the Poly Haven API for the authors
and writes `assets/credits.json` and **`CREDITS.md`**: name, source URL, authors, licence and use
of every asset, plus the derived assets (foliage atlases, signs) and the data sources
(Catastro, OpenStreetMap ODbL, MDT05 CNIG CC BY 4.0). The CC0 legal text is in
`LICENSES/CC0-1.0.txt`. The GLB carries the same credit in `asset.copyright`, and the scene
extras list every asset (`third_party_assets`).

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

## Revision 3: terrain from the DEM + streets from OSM (scripts/prep_site.py, blender/site_*.py)

### Data
* **DEM**: `ws/barajas/norm/dem_orthometric.tif` (EPSG:25830, 5 m, orthometric, the same DEM the
  tileset uses). MDT05 has 1–2 m steps between neighbouring cells around buildings, so the
  window is median-filtered (3×3) and Gaussian-blurred (σ = 1.6 px ≈ 8 m), then sampled
  bilinearly on a 1 m grid covering the selection + 25 m. Heights are local: `z0` (DEM at the
  region centre, e.g. 624.0 m) is stored in the site JSON and in every object's
  `origin_utm_epsg25830 = [x, y, z0]`.
* **OSM**: `scripts/extract_osm.py` streams `madrid-latest.osm.pbf` with pyosmium (node location
  index) and keeps the `highway=*` ways, the street-furniture nodes (trees, benches, bins, bollards,
  fountains, lamps, crossings) and the park/landuse areas around the centre (→ `data/osm_barajas.json`).
  Madrid's OSM is rich here: carriageway lanes, `parking:*` tags, `footway=crossing` ways, sidewalks.
* Python libraries live in a project venv (`.venv`, `requirements.txt`): osmium, numpy, scipy,
  tifffile, shapely, pillow. Blender's own Python only runs the GN build.

### Buildings on the terrain
* Each building's base = min terrain along its footprint outline + 0.15 m (sidewalk height),
  so no corner ever floats; the object is moved to that z (`B_*.location.z`).
* The building solid and the granite plinth now start 1.2 m below the ground floor (`FOUND` in
  main_tree.py), so on the uphill side the wall disappears into the terrain instead of floating.
* The old per-facade sidewalks of the building tree were removed; streets are a separate system.
* prep.py `--osm`: an exposed facade only counts as a *street* front (doors, shops, portals,
  gas risers, lamps...) if an OSM street or path passes within ~13 m in front of it. Facades on
  private yards inside the block now get windows only, which matches what you see in Barajas.

### Street layout (2D, shapely, in prep_site.py)
1. **Carriageway**: for every car road (`residential`, `tertiary`...) the lanes (`lanes`, or 1/2
   depending on `oneway`) × lane width plus parking strips (`parking:left/right/both`, parallel
   2.2 m, diagonal 4.4 m) on the correct side. **Straight curbs**: rather than clipping the road to
   the facades (which copied every facade jog into the curb), each side of each segment is sized
   from the 20th percentile of the clearance to the facades (rays every 1.5 m) minus 1.5 m of
   minimum sidewalk. Union → morphological closing (r = 3.5 m) = **curb fillets at junctions** →
   safety clip 0.9 m from facades → opening to drop slivers.
2. **Curb** = 18 cm band outside the carriageway; **gutter (rigola)** = 32 cm band inside it.
3. **Sidewalk** = up to 5 m around the road, cut by the buildings; leftover strips narrower
   than ~2.6 m and small leftovers (< 25 m²) touching the sidewalk are swallowed into it.
4. **Setts** (plataforma única): `living_street` / `pedestrian` ways buffered to fill the street
   between facades (8 m), granite setts, flush; the raised sidewalk of a car road keeps priority
   within 3 m of it.
5. **Grass**: OSM parks/gardens. **Ground**: everything else (private yards, under buildings).
6. **Yard walls (tapias)**: where a yard meets public space, a line 15 cm inside the yard.
7. **Markings**: centre line (dashed 3/4.5 m) on two-way roads, lane dividers on multi-lane
   one-ways, edge lines on tertiary/secondary roads, parking-lane edges with 5 m bay ticks
   on the parking side; removed within 7 m of junctions and around crossings.
8. **Zebra crossings**: OSM `footway=crossing` ways clipped to the carriageway (+ crossing nodes
   without a way → perpendicular segment across the road).
9. Curb lines (carriageway boundary oriented with the road on the LEFT), road axes, point
   features, context footprints (neighbouring buildings that are not generated) with their base.

### Geometry Nodes: SB_Site (blender/site_tree.py)
* **Terrain solid**: the 1 m grid mesh is flipped, extruded 1 m down and capped with the original
  → a closed solid. For each surface class, the class polygons (edge loops → Mesh to Curve → Fill
  Curve) are extruded into a tall prism, and **Boolean INTERSECT (Manifold) with the terrain solid
  raised by the class height** gives a surface that follows the DEM exactly, with exact class
  borders and **real vertical curb faces** (sidewalk +15 cm, curb +16 cm, setts +3 cm, grass +4 cm).
* **Markings / zebras / bay ticks**: points every 0.5 m along the lines (Curve to Points), a
  paint quad per point (dash pattern from the spline length), realized and draped vertex by vertex
  onto the road surface with a ray cast (+6 mm), anything not over the road deleted.
* **Repair patches**: Poisson points on the asphalt → darker asphalt quads, draped (+3 mm).
* **Storm drains** every 14 m in the gutter (not on crossings), **manholes** every ~19 m along
  the road axes (Poly Haven `water_manhole_cover`, decimated), rigid: only the anchor point is
  draped.
* **Street furniture** (layer 1): Madrid-style lamp posts (Poly Haven `street_lamp_01` cast-iron
  post, decimated to 20 %, + procedural lantern head) every 21 m at 0.65 m from the curb where
  the sidewalk is wide enough; a litter bin next to ~45 % of them; cast-iron **bollards** every
  1.6 m along the curb 2.5–7.5 m either side of each zebra crossing; OSM trees, benches, bins,
  bollards, fountains, lamps; **trees in the private yards** (Poisson, ≥ 3 m from facades,
  ≥ 2 m from the yard walls). Clearances use Geometry Proximity against all footprints.
* **Tapias**: 0.8 m wall segments along the wall lines, standing on the terrain (2.3 m + 0.6 m
  buried), whitewash or brick per wall, stone coping.
* **Context massing** (layer 2): neighbouring catastro buildings as plain light extrusions (floors ×
  3 m) on their own terrain base, so the streets are framed (the full generator only runs on
  the selected buildings).
* (Superseded in revision 4: the furniture layer and site_kits.py were replaced by the planned,
  instanced props of props_kits.py / props_tree.py.)
* Output objects: `Site_Ground` (surfaces, markings, drains, manholes, walls) and `Site_Context`;
  same node group with a `Layer` input.
* New CC0 textures: asphalt_02 (road), worn_asphalt (patches), asphalt_04 (gutter), granite_tile
  (curb), concrete_tiles (sidewalk), square_cobblestone (setts), leafy_grass, park_dirt.

### Roadblocks (revision 3)
* GN **Mesh Cone has its base at z = 0** (the cylinder is centred) → bollard shafts floated 36 cm
  above their base disc. The helper now translates cones by their bottom.
* **Curve to Points "Rotation" aligns Z with the tangent** → lamps lying down, paint quads standing
  up. All curve-point instancing now uses a yaw-only rotation from `atan2(tangent)`.
* Per-vertex draping of rigid objects (manholes/drains) stretched them where some vertices missed
  the road → only the anchor points are draped; points without a surface below are deleted.
* Poly Haven trees are 2–4 M triangles (modelled leaves, no alpha cards) → unusable in a GLB;
  procedural trees instead (see ideas). The street lamp head model is a wall lantern → replaced by
  a GN lantern head on the cast-iron post.
* Clipping the carriageway to the facades produced wavy curbs → width from facade clearance.
* shapely intersections return `GeometryCollection`s of `MultiLineString`s → flatten recursively
  (the yard walls were silently dropped).
* The excluded input collection is not in the view layer, so imported models must be joined
  before moving them there.

## Revision 4: realistic trees, street furniture plan, LODs, first optimisation

### Trees (blender/props_kits.py `kit_tree`, scripts/make_textures.py)
* Poly Haven tree models are 2–4 M triangles, so the trees stay procedural, but now with **real leaf
  textures**: `make_textures.py` cuts the leaf sprites out of the Poly Haven `jacaranda_tree`,
  `island_tree_02` leaf textures (alpha connected components, PCA-oriented), builds a 2×2 atlas
  per species of *twig clusters* (twig + leaves, colour-jittered) and bleeds the colours into
  the transparent pixels (no dark fringes with mipmaps). The plane-tree leaf (palmate, 5 lobes)
  is cut from a leaf texture with a polar silhouette.
* Three Madrid street species: **plátano de sombra** (Plane, wide sidewalks, ≥ 5.2 m),
  **acacia del Japón** (Sophora, ≥ 3.9 m), **aligustre** (Privet, narrow streets / yards). Each has
  its own bark texture (bark_platanus, tree_bark_03, chinese_hackberry_bark).
* Skeleton in GN: noisy tapered trunk with a flared base; scaffold branches sampled along the
  trunk (Sample Curve) with golden-angle azimuths, elevation/length by height, droop and noise
  bends, aligned with Align Rotation to Vector; secondary branches from Curve to Points; tubes
  with a Curve Arc profile, radius-driven, UV-mapped along the branch.
* Foliage: alpha-tested cards (glTF MASK) on the branch tips plus a crown envelope (points on a
  noisy ellipsoid shell, 62–100 % depth). **Normals of the cards point out of the crown
  ellipsoid** (Set Mesh Normal, free) → the crown shades like a volume, no flat-card look.
* 2 variants per species and 3 LODs (≈4.5 k / 1.6 k / 0.65 k tris): LOD1 has fewer bigger
  cards and no secondary branches, LOD2 is the trunk + a few big crown cards.

### Street furniture plan (scripts/furniture.py, run by prep_site.py)
Placement is done in Python (2D shapely, exact clearances), the geometry in GN. The curbs are
sampled every metre (sidewalk width, facade behind, corner, parking lane), then passes place:
* zebra crossings: a pair of bollards each side of every crossing end + an S-13 sign;
  bollards across pedestrian street mouths;
* lamp posts every ~22 m 0.45 m from the curb where the sidewalk leaves 1.5 m free, otherwise
  **wall lanterns** on the facade at 3.6 m (narrow old-town streets); wall lanterns alternating
  sides in pedestrian streets;
* street trees with tree pits every ~8 m on wide sidewalks (species by width; 25 % of streets
  stay without trees), park trees, a few yard trees (Poisson, kept away from walls);
* container groups (glass igloo, paper igloo, rear loaders: rest / packaging / organic) in the
  parking lane, bins, benches, bike racks, parking meters, no-parking signs, planters + benches
  in wide pedestrian streets, OSM benches/bins/fountains/bollards.
* **Not overcrowded**: every kind has a footprint radius, a same-kind spacing (bins 32 m,
  benches 28 m, …), pair spacings (tree↔lamp 3.6 m …), a 1.5 m free walking strip, caps per
  region, nothing on crossings / corners / doors. Result: ~100 props for the main block,
  ~80 for the old town.
* Output: `props` in data/site_input_*.json = kind, variant, x, y, z (on the surface), yaw, scale.
  `scripts/plot_site.py` draws them for checking.

### Street lamps
The old lamp was a decimated post with a procedural head. Now the **full Poly Haven
`street_lamp_01`** (Victorian cast-iron lantern post, 30 k tris) is used, with decimated LODs
(30 % / 6 % / 2 %), and **`street_lamp_02`** (wall-bracket lantern) for the facade lanterns,
re-oriented so its arm points away from the wall.

### Props in GN (blender/props_tree.py)
One node group per category and LOD (`SB_Props_<Cat>_L<n>`) instances the kit of each prop
(kind/variant selection) on the `SB_Props` points, **without realizing**: the glTF exporter
(`export_gn_mesh`) then writes each kit once and one node per prop, and Godot shares the mesh.
Non-foliage kits get smooth shading with sharp edges > 35°.

### Level of detail
* Distances in `blender/lod.py` (metres): Buildings 0–70 / 70–260 / 260–4000, Trees 0–45 /
  45–170 / 170–900, Lamps 0–35 / 35–140 / 140–450, Medium props 0–35 / 35–110 / 110–300,
  Small props 0–25 / 25–70 (then culled).
* Buildings: empty `B_<ref>` (catastro extras) with `B_<ref>_LOD0/1/2` children, same GN tree
  with an `LOD` input (Switch is lazy, only the requested level is evaluated):
  * LOD1: no plants, ACs, pipes/cables, gas risers, lanterns, antennas; facade kits rebuilt with
    sparser railing bars and no forged rings (`kits.build_facade(M, lod=1)`), ≈ 45 % of LOD0;
  * LOD2: massing without booleans + plinth, bands, cornices, parapets, pitched roofs and flat
    window/door decal quads, ≈ 1.5 % of LOD0.
* Props: `Props_<Trees|Lamps|Medium|Small>_LOD<n>`.
* Every LOD object has glTF extras `lod_group`, `lod`, `lod_range`.
  **`godot/procedural_buildings_import.gd`** (EditorScenePostImport) sets
  `visibility_range_begin/end` (+ dithered fade margins) from them and turns shadows off on far
  levels.

### Optimisation (first pass)
* Props instanced (above). Textures: 2k colour only for large surfaces (walls, roofs, ground),
  1k for everything else and all normal/roughness maps (`textures/1k/`, made by make_textures).
* GLB textures as **WebP** (`EXT_texture_webp`, supported by Godot 4): 94 images, 28 MB.
* Main block GLB: **118 MB with three building LODs and all props**, was ~300 MB with one LOD
  and no props. LOD0 view 1.59 M tris, LOD1 0.67 M, LOD2 0.21 M.
  Remaining size is LOD0 building geometry (flat-shaded vertices: positions + normals + UVs).
* Godot supports neither Draco nor meshopt compression in glTF, so they are not used.
* prep_site.py: a shapely `buffer` of the whole sidewalk inside a loop took 154 s on the main
  block; hoisted → whole prep 3 s.

### Roadblocks (revision 4)
* **Blender 5.x Curve to Mesh no longer scales the profile by the curve radius** (the trees were
  giant boxes); the `Scale` input must be fed the Radius field.
* Palmate leaves composited on black gave dark patches → composite over the mean leaf colour.
* Same-kind spacing rejected container groups and bollard pairs → explicit pair exemptions.
* The wall-lantern orientation could not be guessed from the bbox (the lantern is taller than the
  wall plate) → fixed orientation for that model.
* No openly licensed Madrid "farola fernandina" model downloadable without login → Poly Haven
  Victorian post (similar silhouette).

## Revision 5: Huelva city centre (a bigger region) + kit instancing

### Region
* Workspace `C:\Repos\spain_tileset_generator\ws\huelva` (catastro `21900.zip` = Huelva city, OSM
  `andalucia-latest.osm.pbf`, DEM `norm/dem_orthometric.tif`). Centre: Plaza de las Monjas /
  Plaza de la Constitución (37.2568 N, 6.9505 W → EPSG:25830 149611, 4130680), radius 100 m
  → **48 buildings, 274 parts, 1079 facade segments** (≈ 3.5× the Barajas block), site 283 × 275 m.
* `.\run.ps1 -Region huelva -Radius 100 -ExtractHalf 250 -OsmHalf 400` runs the whole thing.

### Problems found and fixed
* **Catastro of Huelva is in EPSG:25829** (UTM zone 29) while the tileset, DEM and OSM extraction use
  EPSG:25830. `extract_catastro.py` now reads the srsName and reprojects (inverse + forward UTM
  in `scripts/utm.py`, mm round-trip); verified against the PNOA orthophoto of the workspace.
* The centre is pedestrian (no car roads in OSM inside the box). With no asphalt / curb / sidewalk
  polygons, the site tree's **Boolean INTERSECT with an empty prism returned the whole terrain solid**
  → a terrain copy at curb height covered everything with the curb material. Empty classes are now
  skipped (`site_tree.build(present=...)`).
* **Plaza de las Monjas** is an OSM `leisure=park` named "Plaza …" → paved square with tree pits and
  benches instead of a lawn (Spanish plazas tagged as parks). Large leftover areas mostly open to
  pedestrian space are paved plazas, not private yards (no tapias around them).
* No litter bins in a fully pedestrian centre → bins along pedestrian-street facades; no yard trees in
  small light wells (< 150 m²); per-region caps (benches, container groups…) scale with the site area.
* **GLB size**: realized facade kits made Huelva 539 MB. Facade kits (windows, balconies, blinds — 4
  pre-scaled roll heights —, awnings, shutters, ACs, lanterns, antennas, shop signs) now stay GN
  instances. The Blender 5.3 glTF exporter fails ("StructRNA of type Mesh has been removed") when
  several objects sharing one node group output instances, so before the export
  `blender/export_util.py` converts them into ordinary objects sharing one mesh per kit — which also
  dedups identical kits **across buildings**: Huelva 11 669 kit pieces → 69 meshes (61 k tris).
  Godot's import script turns them into MultiMeshInstance3D nodes (tested headless with Godot 4.7.2:
  Barajas 2 342 kit/prop nodes → 388 MultiMeshes, ranges applied).
* Sizes: Barajas main 118 → 58 MB; Huelva 539 → ~127 MB.
* Blender crashed once (depsgraph rebuild) right after creating ~12 k objects for the export; the GN
  kit objects are now disabled during the export and the depsgraph is updated explicitly.

## How to run
```powershell
.\run.ps1                                                   # Barajas test block (13 buildings)
.\run.ps1 -OffsetX 90 -OffsetY -80 -Radius 40 -Name barajas_oldtown
.\run.ps1 -Region huelva -Radius 100 -ExtractHalf 250 -OsmHalf 400   # Huelva centre (48 buildings)
.\run.ps1 -NoRender                                         # skip the Cycles previews
```
Steps inside: `scripts/assets.py` (downloads missing CC0 assets, writes CREDITS.md) →
`scripts/make_textures.py` (foliage atlases, signs, 1k copies) → `scripts/extract_catastro.py` (only if `data/barajas_center.json` is missing;
takes ~1–2 min streaming the 2.6 GB Madrid zip) → `scripts/extract_osm.py` (only if
`data/osm_barajas.json` is missing, ~1 min) → `scripts/prep.py --osm` → `scripts/prep_site.py`
(DEM + streets + furniture plan, ~3 s) → Blender `blender/build.py` (≈30 s build, ≈50 s export,
≈3 min previews incl. prop close-ups). `blender/verify_glb.py <glb> <input> <out> [lod]` renders the
exported GLB at one level of detail.
`-NoSite` builds the buildings alone on a flat ground plane (old behaviour).
First time: `python -m venv .venv; .venv\Scripts\pip install -r requirements.txt`.

## Outputs (out/)
* `barajas_buildings.glb` – main deliverable: 13 buildings (`B_<catastro ref>` with
  `_LOD0/1/2` meshes) + `Site_Ground` (terrain, roads, sidewalks, markings, walls) + instanced
  `Props_<Cat>_LOD<n>` + `Site_Context`; 118 MB, LOD0 view 1.59 M tris.
* `barajas_oldtown.glb` – second test region (9 buildings), 87 MB, LOD0 view 1.13 M tris.
* `*_prop_<kind>.png` – close-ups of the street props.
* `*_road_N.png` – previews standing on the road axes.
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
* Set `godot/procedural_buildings_import.gd` as the GLB's *Import Script* to get the LOD
  visibility ranges (also disable Godot's automatic mesh LOD generation for these files if you
  prefer only the explicit levels). Foliage uses alpha scissor (MASK), double-sided.
* Lamp glass has a weak emission so lanterns read at night.
* Heights: local z = orthometric height − z0 (`origin_utm_epsg25830[2]`), from the same DEM
  as the tileset, so the block drops onto the Godot terrain at y_world = z0 + local_y.
  The site terrain only covers the selection box; it ends with a 1 m skirt (diorama edge).
* `Site_Context` is preview context – drop it if the real city is generated around.

## Known limitations
* Polygon holes (14/807 polygons in the box) are filled; courtyards inside a single part
  are lost (courtyards made of separate 0-floor parts work).
* Pitched roofs only on convex parts with ≤ 8 vertices; other parts get flat roofs.
* Facade runs come from cleaned catastro edges; very short runs (< 1.7 m) get no windows.
* Parts of neighbouring buildings outside the selection are treated as present (their
  walls are not generated, so party walls show as medianeras) – correct for a full city run.
* Floor heights are generic (3.3 / 3.9 m ground floor, 2.95 m upper floors); catastro has
  no heights.
* LOD0 building meshes are large (flat-shaded, booleans); props and trees are instanced.

## Ideas / next steps
* Lowered curbs (vados) at crossings, give-way/stop lines and lane arrows at junctions, SER
  parking bay colours, parked cars, traffic signs from OSM `traffic_sign`.
* Steeper sites: step the ground floor per facade run instead of one base per building.
* **More optimisation**: facade plants as instances too, merge flat-colour materials into an
  atlas, KTX2/Basis textures once Godot supports them in glTF, MultiMesh conversion of the
  prop instances in the import script, per-tile merging of LOD2 buildings, impostors for trees
  beyond 400 m.
* Use `cat_dwellings` / `cat_units` to estimate bay widths and number of doors.
* Read OSM `building:levels`, `roof:shape`, shop tags (OSM shop names → sign text).
* Miradores (glazed bay windows), corner chamfers (chaflanes) in Ensanche-style blocks,
  roof terraces with pergolas, solar panels on newer roofs, graffiti decals on medianeras.
* Straight-skeleton roofs for concave footprints (bpypolyskel-like) instead of the flat
  fallback.
* Run per catastro tile in batch to fill the whole Barajas tileset database.
