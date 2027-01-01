# Procedural Spanish buildings from Catastro → Blender Geometry Nodes → glTF

Progress log, approach, roadblocks and ideas. Newest notes are appended at the bottom.

## Goal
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
* (Before revision 8, see there for what changed.) **Geometry Nodes**: everything geometric: massing extrusion, window/door/shop placement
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
6. **Booleans (Exact solver, see Revision 7)**: Union(massing, plinth, bands, cornices) − cutters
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

### Trees (replaced in revision 13)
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
* Distances in `blender/lod.py` (metres): Buildings 0–70 / 70–180 / 180–500 / 500–4000 (three levels until revision 13), Trees 0–45 /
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
  Godot's import script turns them into MultiMeshInstance3D nodes (Barajas 2 342 kit/prop nodes →
  388 MultiMeshes, ranges applied). *Correction (revision 6): that test was a headless import, and
  the headless dummy renderer drops MultiMesh transforms — see below.*
* Sizes: Barajas main 118 → 58 MB; Huelva 539 → ~127 MB.
* Blender crashed once (depsgraph rebuild) right after creating ~12 k objects for the export; the GN
  kit objects are now disabled during the export and the depsgraph is updated explicitly.

## Revision 6: Godot test project (`godot/huelva_demo/`)
A Godot 4.8 project to fly a free camera around the Huelva output, using the repository's import
script. It also adds the surroundings, a sun cycle, and night lighting. See its `README.md` for setup and controls.

### Surroundings (`scripts/make_backdrop.py`)
The generated block covers only 283 × 275 m. So that the world doesn't end at its edge, a cheap far field is built from the same open data and written as one GLB plus an 8k JPEG:
* **Terrain:**
  * The DEM as 3 nested grids: 4 m out to 640 m, 16 m out to 1.6 km, 64 m out to 4 km.
  * Each level's outer border follows the coarser level's edges, so there are no cracks.
  * There's a hole where the site's own ground is, and the backdrop sits 12 cm lower.
  * A far ring runs to 40 km; its first 600 m rim stays above water.
  * Texture: the PNOA orthophoto, from the 1 m overview level of the workspace ortho.
* **Water:**
  * The DEM flattens the estuary at about 1.3 m, the same as the marsh, so it can't locate the water. OSM `natural=water` areas can: 57 polygons, 17.7 km².
  * Those areas are rasterised onto the DEM, the terrain is carved 2.5 m under them, and the rest is raised above the water plane.
  * The workspace's `sea.gpkg` only covers the open sea, which is outside the view.
* **City:** every Catastro building part within 2 km, outside the site box:
  * 26.5 k parts, extruded to floors × 3.05 m, in 59 chunks of 500 m.
  * Roofs are triangulated with `shapely.constrained_delaunay_triangles`, which keeps courtyards.
  * Walls carry UV = (metres along the wall, height) and COLOR = (plaster tint, per-building random) for a procedural facade shader.
  * The shader draws windows, blinds, balconies and shopfronts. It fades to the average colour below a few pixels per bay, and lights windows at night. Roofs sample the orthophoto by world position.
* The generated GLB's plain `Site_Context` blocks get the same shader, with world-space UVs.

### Import fixes found by actually looking at it in Godot
* **Headless imports put every MultiMesh instance at the origin.**
  * Godot's `--headless` dummy renderer doesn't store MultiMesh data. The import ran without errors, but every merged window, tree and lamp sat at the site centre: a pile of stair huts in the plaza, and no trees.
  * The earlier Barajas check only counted nodes.
  * Now:
    * Import with a real renderer (editor, or `--import` without `--headless`).
    * The import script detects headless and keeps plain MeshInstance3D nodes there.
    * The demo's `setup.ps1` imports with a window.
* **Visibility ranges are measured from the centre of a node's bounds.**
  * One MultiMesh per mesh spread over the whole site, so its centre was often more than 45 m away. The trees never showed at close range, and kits of large buildings switched off too early.
  * MultiMeshes are now grouped by mesh and by 32 m ground cell.

* **Broken / see-through buildings and swimming textures** (user report after the first version):
  * **Godot's automatic mesh LOD (`meshes/generate_lods`, on by default) decimated the building meshes by itself.** It tore holes in walls, made rooftop boxes see-through, and the levels kept changing as the camera moved, so textures swam. It's now off for the city GLB, which has its own levels.
  * **The 32 m cells had also been applied to facade kits.** Windows then switched from a different centre than the wall shell, whose openings they fill, so parts of a facade showed bare openings.
    * Kits are now one MultiMesh per mesh per building, with `custom_aabb` = the shell's bounds.
    * They switch exactly with the shell; only street props use cells.
  * **The dithered `VISIBILITY_RANGE_FADE_SELF` cross-fade made both levels half see-through.** Levels now switch without fade; the margin is only hysteresis.
  * **The remaining shimmer was sub-pixel aliasing.** A 1 cm camera-shift test showed no z-fighting, only aliasing of grates, railings, leaves and cobble normals, plus SSAO/SSIL/SSR noise crawling with the camera. FSR2 at native resolution (scale 1.0) is now the temporal anti-aliasing on High/Ultra.
  * Cost: without the automatic decimation the densest street view draws 9–14 M primitives, at 38–61 fps on an RTX 2080 Ti.
* The on-screen UI was removed: the demo is a plain visual application, with keys only.

### Look
* **Sky:** a custom shader with gradient, Mie glow, sun disk, two cloud layers, stars and moon, driven by uniforms. The moon light at night doesn't turn the sky blue.
* **Sun:**
  * The real solar position for 37.26 N, mid June, with CEST clock time.
  * Light energy and colour follow its elevation.
  * Exposure, fog colour and volumetric fog albedo follow dusk.
* **Rendering:**
  * 4-split PSSM, 8k shadow map, soft PCSS.
  * SSAO, SSIL, SSR, volumetric fog (light), exponential height fog, glow, ACES.
  * F2 quality presets; Ultra adds SDFGI.
* **Night:**
  * An OmniLight3D at every street lamp, with distance fade.
  * The `Lamp_Glass` and `street_lamp_02_glass` materials glow.
  * About 40% of the backdrop windows are lit.
* **Screenshot tour:** `-- --tour=<dir>` checks each change and logs fps, draw calls and primitives per stop.
* **Measured** on an RTX 2080 Ti at 1600×900, High quality, after the fixes above:
  * 38–61 fps (vsync);
  * up to ~7 k draw calls including shadow passes.

## Revision 7: see-through building, flicker, awnings, Ultra quality

### Problems found and fixed
* **A whole building was see-through** (Huelva `1854001PB8215S`, 17 parts):
  * the Manifold boolean silently dropped most of its walls at LOD0/LOD1 (478 m² of wall instead of
    6,117 m²). LOD2 has no booleans, so the building also "went transparent" as the camera crossed
    the 260 m LOD switch;
  * the building shell's Union / Difference now uses the **Exact** solver. The build time barely changed
    (geometry ready at 324 s). The site tree's terrain INTERSECTs keep Manifold;
  * checked: after the rebuild, every building's LOD0/LOD1 wall area is within normal range of its
    LOD2 massing. The remaining "inward" wall faces are the inner faces of the parapets.
* **Balcony / sill flicker (z-fighting)**: kit faces were coplanar with the cut shell:
  * the window sill top was at the cutter's reveal floor; it is now 1.2 cm higher;
  * the balcony slab top was at the door reveal floor; it is now 1.6 cm higher;
  * the moulding underside was at the floor band's underside (−0.17 m); the moulding now runs
    −0.19 to −0.12 m and the brackets sink 3 cm into the wall.
* **Awnings (toldos)**:
  * new kit with a canvas subdivided along the slope with a 4 cm sag, a scalloped valance with
    7 tabs, an aluminium front bar, roller box, arms and wall brackets;
  * 6 woven-canvas materials (green, orange, brown, blue, red, plain terracotta) with diffuse,
    roughness and normal maps (`scripts/make_textures.py`, `make_awnings`): 4.7 mm plain weave,
    sun-bleached streaks, dirt.

### Godot demo
* **Ultra is the default**:
  * 16k 32-bit sun shadow map, ultra soft shadows, tighter cascade splits, 1,100 m shadow distance;
  * SSAO / SSIL at ultra and full resolution, SSR high roughness quality;
  * 128³ volumetric fog, SDFGI, 16× anisotropic filtering, shadow-casting street lamps at night.
* **New capture modes**:
  * `-- --fly=<dir>` moves the camera at a constant velocity along 3 paths that cross the LOD
    thresholds and saves every 3rd frame. A frame-to-frame transient detector run on the result
    found no LOD flashes;
  * `-- --shot=x,y,z,tx,ty,tz,hour,file.png` takes single views (repeatable).
* **Measured** (RTX 2080 Ti, 1600×900, Ultra): 35–45 fps while flying over the old town.

## Revision 8: a much richer city, varied pavement, nothing colliding

### Planned pieces instead of pieces scattered by nodes
* `scripts/facade.py` (called by `prep.py`) designs every facade: one of six families (`eclectic`, `andaluz`, `regional`,
  `block`, `modern`, `civic`) from the year, use and size, then every opening, moulding, balcony, sign and roof object. It
  writes point lists (`openings`, `trims`, `decor`, `shops`) into the input json.
* A piece is named by a string, `kit|{json parameters}`. `blender/facade_kits.py` and `blender/street_kits.py` build each
  distinct one once per level of detail as a plain mesh (`blender/meshkit.py`: boxes, sweeps, lathes), or import a model
  (`model|{"n": ...}`). `blender/kit_library.py` puts them in collections, and the node trees pick them by index
  (Collection Info → Pick Instance). New piece = new function in the kit file + one `put()` in the planner.
* Facade frame: +X along the wall (left for someone looking at it), +Y outwards, +Z up.
* `prep.py --ring 25` also generates every building that reaches into the site box, so streets have two finished sides.

### Streets (`scripts/street_life.py`, `scripts/paving_textures.py`)
* Pavements (granite setts in fans, slabs, Portuguese-style mosaic, brick, hydraulic tiles) are generated as 8 m textures and
  turned to follow each street, with stains, leaves, grates and covers laid over them, so no repeat is visible.
* Terraces with parasols, shade sails, light strings, garlands, planters, fountains, kiosks, a bandstand, adverts, crates.
  These are improvised: they follow rules (free width, distance to doors), not source data.

### No collisions (`blender/collisions.py`)
Runs inside `build.py` with the real meshes, triangle against triangle (BVH trees in a 2 m grid):
1. fixed pieces (balconies, frames, shop fronts...) are laid first; where two meet, mostly in inner corners, the one listed in
   `YIELD` goes, and when two openings meet the second one is closed, with its hole and what stands on it;
2. loose pieces (`LOOSE`, `STREET`) are shifted, then shrunk, and left out if nothing fits;
3. `audit()` counts the pairs that still cut each other. The build log must say `pieces that still cut each other: none`.

`FITS` lists pieces that are made to touch. Limits: mouldings (`trims`) are only tested against loose pieces, furniture props
use boxes, trees are not tested, and parts inside one kit (flower box on its rail) have to be right by design.

### Roadblocks (revision 8)
* One boolean over all parts and mouldings of a building walled up windows or lost walls, and a DIFFERENCE with an empty first
  mesh returns the cutters. Now every part and every moulding is cut on its own (For Each Geometry Element).
  Each boolean solver still fails on a few parts, so `build.py` shoots a ray at every square metre of facade and at every
  opening, and tries the other solvers on the parts that fail (`pick_solvers`). The log reports what is left: `buildings with
  missing walls` (none) and `buildings with walled-up openings` (15 of about 5,450).
* The glTF exporter walked through all instances once per object (`export_gn_mesh`) and evaluated the scene again for every
  object with a modifier. `export_util.py` now hands it plain objects only: hours became about 5 minutes for 95 buildings.
* A model that uses its opacity map as colour gave a texture without an image, and Godot refused the whole GLB.
* After a failed import Godot writes `valid=false` into the `.import` file and doesn't try again: restore that file.

### Surroundings and Godot
* `make_backdrop.py` adds parapets and stair boxes and skips the buildings that are generated; the `city.gdshader` windows have
  frames, curtains, blinds and weathering.
* The import script has a `Street` range (0-45, 45-140, 140-600 m).

## Revision 9: a generator with styles

Huelva is now one use of a general generator. `scripts/generate.py <style>` builds a small sample (one crossing, four corners)
of any style in `styles/`; the real-data steps of `run.ps1` are unchanged. The documentation (`mkdocs serve`) shows each sample as
a 3D model. For using it, read `docs/make-a-style.md`. Decisions worth knowing:

* `scripts/families.py`: a building family only decides what goes where on one facade run; the pieces are kits
  (`world_kits`, `nature_kits`, `vehicle_kits`, `place_kits` in `blender/`), so the collision check covers them without extra work.
* `scripts/layout.py` writes the same two files as the cadastre and OSM extracts, plus lawns, things and fences. A layout has
  its own coordinates (`crs: local`) and a relief formula in place of the DEM.
* Roof pitch, overhang, material and flat-roof surface are attributes of every building part.
* Blank party walls (medianeras) keep their own material only in the Andalusian style and in real towns.
* The missing-wall check looks 0.7 m into the wall, because belfry openings and church doors are half a metre deep.
* Web models (`web/optimize.mjs`): LOD0 only, repeated pieces as GPU instances, WebP, meshopt. About a fifth of the full GLB.

## Revision 10: several styles in one place

`prep.py` and `prep_site.py` take `--zones <file.geojson>`; without it their output is the same as before. For using it, read
`docs/area-types.md`. Decisions worth knowing:

* `scripts/style_map.py` looks a building up at a point displaced by a hash of its reference, up to half the transition. Every
  building is decided on its own, so neighbouring tiles agree without exchanging anything.
* The same rule exists in JavaScript (the map) and C++ (the simple buildings of the tiler) in spain_tileset_generator.
  `python scripts/style_map.py` writes `data/style_map_vectors.json`; copy it to `tools/atlas/tests/` there and run both test
  suites after any change to the rule.
* `scripts/street_zones.py`: a street changes style only at crossings, because a paving that follows every building looks like
  patches. Yards follow the closest building instead: when they followed the street, a family house stood on office paving.
* Paving that differs by zone is a surface class with its material, `class@material`, up to the Geometry Nodes.
* Blank party walls stay unpainted plaster only on buildings of an Andalusian zone; a tower keeps its own cladding.
* Signs keep one language over the whole map (`lang`), or a transition would mix English and Spanish shops.

## Revision 11: surfaces, people, lit windows, lighter clutter

* **Small surfaces** (`scripts/detail_textures.py`): a third to a half of the materials were one flat colour. `flat()` in
  `blender/materials.py` now looks the name up in `DETAIL` and gives the colour a picture of what it is made of (paint, car
  lacquer, iron, zinc, plastic, cloth, clay, rubber, road paint, render, hair). A new material gets it by its name; `plain=True` opts out.
* **Walls** use `aged_*` pictures: three by three repeats of the scan with rain runs, soot, repairs and cracks across them, so a
  facade no longer repeats every few metres. On top, `Facade.age()` puts decals (runs under sills, damp at the foot, fallen
  plaster) between the openings, more of them on older houses.
* **Lit rooms**: a share of the panes uses `Window_Interior_Lit_*`, with a second picture of the room at night as emission and
  the custom property `lit_share` (glTF extras). An engine that knows it lights each kind of room by the hour; emission is close to zero otherwise.
* **People** (`scripts/make_people.py`, `blender/people_kits.py`, `StreetLife.people()`): 18 figures from the MakeHuman base mesh.
  The clothes are the helper surfaces of that mesh, pushed out and cut straight. They need no download, `assets/people` is in the
  repository. Seated ones belong to a chair or a bench, so `collisions.py` lets them touch it and nothing else.
* **Cars** are one skin through about 50 cross-sections (`vehicle_kits.Shell`): a side view, a top view and a section that leans in
  above the belt line. Glass, lamps and pillars are regions of that skin, not boxes on it.
* **Driving lanes stay empty**, for traffic of your own: cars only stand in parking lanes, and `StreetLife.off_road` checks the
  outline of each one against the lanes of every road.
* **Tall road lights** (`Planner.road_lights`, kit `street_light`): 8, 9 or 10 m by the width of the road, every 30 m along both
  curbs of roads with at least 5 m of lanes and parking. The post is on the pavement and the arm reaches 1 m over the lanes.
* **Clutter**: scanned potted plants (176,000 triangles) and air conditioners used half of the triangles of a district. Balconies
  and roofs have `pot_plant` and `aircon` kits (300 to 900 triangles); the scans stay at street level, with a budget (`tris`).

## Revision 12: roofs on any outline, steep streets, landmarks

Real places only had simple roofs, one floor level per building and no public buildings. Request and package of
`scripts/district.py` follow contract 2. Decisions worth knowing:

* `scripts/roofs.py` is a weighted straight skeleton (a wavefront that moves the edges inwards). An edge with speed 0 is a gable
  or a party wall. An upright edge next to an inner corner becomes an eave, or the roof gets a cliff there. Lines are noded on a
  1 mm grid. If an outline defeats it, it is tried again with less overhang and edges moved by millimetres, then without spikes and
  strips under 60 cm. Blender only gets finished faces (`roofs` in the plan). Roofs drawn by a layout keep the old way.
* A courtyard drawn as a hole splits the part into pieces without holes; the walls along the cuts vanish as between any two parts.
* The base of a building is the pavement at its door, not the lowest ground (`prep.py --dem`, `base` and `found` in the plan). The
  plinth steps down with the street, windows and shops of a sloping front follow it, what would be buried is left out.
* `scripts/ground.py` is the only place that reads heights, so that doors and pavements agree.
* `scripts/works.py`: stairs (`highway=steps`), bridges and retaining walls as plain solids (`works` in the site file). A bridge is
  only built where the height model has at least 1.2 m under it; ways side by side share one deck; piers keep off the streets below.
* `scripts/landmarks.py`: churches, markets, town halls, palaces... get a design that fits their outline. It is a building of the
  right kind, not a copy of the real one. Mapped parts with heights are kept.
* Spikes in an outline made the boolean lose whole church walls. Parts are cleaned before anything is planned on them.
* Every part and every moulding is now cut only by the openings near it, not by all of the building: 52 s became 3 s for a palace
  with 470 windows. A building with lost walls is first tried whole with the other solvers, then part by part.

## Revision 13: whole cities in blocks, and a fourth level for buildings

* Until now `scripts/district.py` built a place as one model: at most about 110 m around a point (200 buildings), and two
  neighbouring places would both have built the houses on their shared edge. Now the place is **planned once** (`prep.py --block`,
  `prep_site.py`) and the plan is cut in blocks of about 100 m (`scripts/blocks.py`):
  * a building belongs to the block its centre lies in, a prop to the block it stands in; the ground is clipped at the border, on
    the same terrain grid, so there is no seam. Road markings and wear that reach over the border are cut by the ground of each block;
  * what stands within 5 m of a block comes along as `halo`: it takes part in the collision test and is dropped before anything is built;
  * every block is a Blender run of its own, a few minutes and 3 to 6.5 GB, several at a time. A finished block keeps a stamp (its plan
    and the code), so the same request again builds only what is missing or has changed.
* The loops over all pairs in `prep.py` use grids now (`scripts/near.py`), so the time grows with the size of the place and not with its square.
  The plan of a place without blocks is the same as before, number by number.
* `middle` in the request: a ring of blocks without LOD0 (`closest` 1) around the detailed ones.
* Buildings have **four levels**: 0-70, 70-180, 180-500 and 500-4000 m. The new third one is the old far level (no booleans, windows
  as pictures) plus flat window frames, surrounds, sills, hoods, eaves, ridges, chimneys, laundry and flowers (`mk.mid` in the kits).
  Before, everything but the window pictures disappeared at once at 260 m.
* The request and the package have the contract number 2: `footprints` (rings) instead of `footprint`, `blocks` with `id`, `box`, `closest`.

## Revision 14: trees that look like trees

The trees had 4,500 triangles, three species in the streets and one spray of leaves used at twice its real size.

* **Free models were looked at first.** The scanned trees of Poly Haven have 2 to 4 million triangles each, the lighter free ones no
  clear origin for their leaf pictures. So the scans give the bark, the leaves and the twigs, and the trees are grown here.
* `scripts/foliage.py`: four sprays of leaves for each of 16 species, 2048 pixels, with a normal map. Leaves have their real size:
  a cell of the picture covers 0.4 to 0.95 m (`spray` in `scripts/tree_table.py`).
* `scripts/make_trees.py`: space colonisation. Points fill the crown, the boughs grow towards the free ones, and the thickness of
  each bough follows from the twigs it carries. 48 trees, 4,500 to 54,000 triangles close by, 1,300 to 7,400 from 45 m on.
  Same number, same tree, so nothing has to be stored in the repository.
* **Depth of the crown**: leaves deep inside use a second, darker material on the same picture (`Foliage_X_Inside`). Vertex colours
  would be simpler, but the tiler and the glTF export drop them.
* **From 170 m on a tree is a picture** (`scripts/tree_pictures.py`): side, front and top of the closest level, on two upright cards
  that cross and one that lies where the crown is widest, ten triangles. All 48 trees share one colour picture and one picture of normals,
  2048 x 1536, so all far trees of a tile are one draw call. The normals make sun and shade fall as on the real crown. The
  pictures hold the shade between the leaves, which the flat cards cannot cast. Trees are drawn up to 12 km away.
* **Trees from all sides** (`scripts/tree_views.py`): the cards show what they are as soon as the camera moves, and a wood of them looks
  like rows of the same ball. So each tree also gets 64 pictures, from all over the upper half of the sky (hemi-octahedral: a square that
  folds up to a half sphere), with colour, cover, normals and how far each point stands out. A district's package carries them
  (`tree_views/`); Iris draws one card that turns to the camera and blends the three nearest. Programs that do not know them show the cards.
* **Shadows**: the tiler puts the 45 m level next to the closest one, for the shadow maps only (`extras.shadow_only`); Iris draws
  every tree up to four more times for them.
* The normals of the leaves lie between the ones of the crown, of the bough and of the leaf itself. Only the crown: a smooth
  ball. Only the leaf: noise.
* The photos (`materials.lit_through`) let light through the leaves. glTF has no such thing for cut-out materials; Iris lights
  everything called `Foliage` from behind.
* Cycles needs `transparent_max_bounces` 48, or dense crowns turn black.
* Trees are street pieces like all others (`street_tree`, `tree`), so `collisions.py` keeps balconies, awnings and lamps out of
  the crowns with a hull of trunk and crown. They shrink down to 80 % before they are left out.
* `tree_table.fit` picks the form by the room to the facade and to the lanes. Mapped trees keep their species (`GENUS` in `prep_site.py`).


## Revision 15: everyday clutter
What makes a street look used: bicycles, mopeds, shared electric scooters, deliveries, roadworks, scaffolding, overhead wires,
graffiti and posters. All of it is modelled or drawn here (`blender/clutter_kits.py`, `scripts/clutter_textures.py`: every name,
slogan and tag is invented), apart from a hand truck and a generator from Poly Haven.

* **Where** (`scripts/clutter.py`, run by `street_life.py`): the big things first (roadworks, scaffolding, skips, rows of mopeds
  across the parking lane), then the furniture and the terraces, then the small ones, then the people, who walk around them. Every
  thing has a rectangle as its footprint: inside the pavement or the parking lane, never in a driving lane, on a zebra crossing, in
  front of a door, or where less than 1.2 m would be left to pass. `blender/collisions.py` then tests the real meshes.
* **Roadworks** are a real hole: the pit is cut out of the paving (`life.holes` in `prep_site.py`) and has its own walls and floor.
* **Wires** look for a bare piece of wall on both sides. Their lowest point is 6.2 m above a lane and 4.6 m above a pavement.
  A row of poles takes the side of the road with fewer trees; the closest house gets a wire. Lengths are whole metres,
  stretched to fit, so that few different meshes are needed.
* **Graffiti and posters** (`Facade.marks`) keep clear of windows, pipes, lamps and half-covered mouldings; closed roller shutters
  are painted first. Churches, palaces and houses are spared.
* How much of each: `street.clutter` of a style, see `docs/make-a-style.md`.
* The lanes of a road that runs over a paved square, and trees that the map puts into a road, are now kept or taken out of the
  lanes too: real districts had both.
* Limits: the posters are in Spanish and English whatever the town; wires do not move in the wind.

## Revision 16: every shop its own

Until now 18 trades took turns, with one front in two materials, white capitals of one typeface, and six flat pictures behind the glass.

* `scripts/shops.py` decides the shop of a bay: trade (37, weighed by the style: `buildings.trades`), front, colours, name, lettering, sign,
  hanging sign, awning, room. It draws 14 shops and takes the one that repeats least of what stands nearby. The commoner a trade, the closer the next one of its kind may be (`apart`). The random numbers of a shop are their own, so a
  change there does not change the rest of a facade. One shop in six goes on in the next bay under one wide sign.
* `scripts/shop_names.py`: invented names, small print and words for hanging signs in Spanish, English and German.
* `blender/shop_kits.py`: eight fronts (timber, pub, tiled, stone, steel, aluminium, panel, open to the street), entrances at the side, in the
  middle or set back, doors that stand open; nine kinds of sign, seven kinds of hanging sign, three awnings; what stands on the pavement; café furniture.
* `blender/shop_rooms.py` + `shop_goods.py`: the rooms are real. The opening is cut 1.0 to 2.4 m deep into the solid house and filled with floor, shelves, counter,
  goods, lamps and sometimes a shopkeeper. The planner only does this where the house is deep enough and no other room is in the way (corners);
  elsewhere, for closed shutters and from 70 m on, there is a picture of the same room (`assets/shops/views.jpg`, taken with `tests/take_shop_views.py`: run it after changing rooms).
* Everything in the rooms shares **one** picture (`shop_goods.jpg`) in four materials of different glow. Faces that look up or to the street get the bright one,
  so a shop has light from its lamps although nothing computes it, and a street of shops adds few draw calls.
* The scanned things (fruit, bread, chairs, lamps...) are Poly Haven models reduced once by `scripts/make_goods.py` and kept in the repository.
* Glass has to stay a separate, very smooth pane (`Glass_Shopfront`) and the pictures have to keep the name `Shop_Display`: Iris finds reflecting glass by them.
* `street_life.py` puts things out in front of a shop with their whole footprint checked: on the pavement, off the walking lane, never in front of the door.

## Revision 17: worn and uneven ground

* **Nothing is flat** (`wear.Relief`): the road falls 3 cm to its gutters and is hollow under the wheels, paving has sunk in places,
  a pedestrian street falls to its drain, and the pavement comes down to the road at crossings. The road and the paving are two
  surfaces now (`terrain.road` and `terrain.h`, both every 0.5 m). At walls and at the edge of the place all of it fades to
  nothing, so buildings and neighbouring tiles still fit. **A driving lane stays within 4.5 cm of the terrain** (`wear.LANE`), so
  traffic of your own needs no change.
* **Wear is planned, not scattered** (`wear.Wear`): tyre marks follow each lane and turn, oil lies where cars stop and park,
  brake marks lie before crossings, trenches run between covers, the marking paint is thin where wheels cross it, water stains run
  down the gutter, leaves gather against the kerb, gum lies where people walk, dirt lies at the foot of walls, weeds grow from joints.
  Every item is one row with a material, a height in millimetres and four corners.
* **Pictures** (`scripts/wear_textures.py`) are drawn, with alpha. The road itself is a mix of 8 m of asphalt without a visible repeat.
* `blender/ground_wear.py` cuts each picture by the triangles of the ground below it and lifts it a few millimetres, so it follows
  every dip and never cuts into it. Tyre marks, patches, paint and gutters are always there (`Site_Wear`); small things (gum, cracks,
  drips, leaves) are in cells of 16 m that disappear with distance (`Ground_*`).
* **Kerbs** are single stones with their own small tilt, rounded edges, and chips.
* Style key `street.wear`: 0 is new, 1 an ordinary town (default), 1.5 neglected.

## Revision 18: curated streets
A request may bring `roads` (scripts/district.py): the streets as one network, with the paved area of every junction, the lanes, the paint and
the islands of the roundabouts. The tileset pipeline makes it (its build step `roadnet`) and exports the same network as XML and for SUMO, so the
vehicles of a simulation drive on the lanes of the model. Then `prep_site.py`
* takes the roadway from the network instead of widening the lines of the map: round roundabouts, dual carriageways apart, islands between the
  lanes; the driving lanes are the ones of the simulation. A row of parked cars gets its room outside them, and the pavement comes forward
  7 m before a junction;
* draws lane, centre and edge lines, stop and give-way lines and zebras where the network has them;
* plants the islands of the roundabouts.

Without `roads` (invented towns, older workspaces) nothing changes. Not yet: the arrows on the lanes; bridges still come from the lines of the map.

## Revision 19: measured trees
A tree of the request may carry `height` and `diameter_crown` (the tileset pipeline's build step `lidar` measures them). It gets the variant
of its species with the closest proportions (`closest` in tree_table.py), scaled to that crown and, on its own, to that height. A request with
`"trees": "surveyed"` knows every tree of its place: none is made up in streets, squares, parks and yards.

## Revision 20: every model looked at again
All models of the kits were photographed one by one with their triangles per level (`tests/models.py`) and the weak ones made anew:
cars, vans and lorries (free models of real ones, `assets/vehicles/README.md`), street furniture (`props_kits.py`), hedges, shrubs,
flower beds, ivy, terraces, laundry, garden things, barrels, the beach, boat, forklift and the machines of the airport.
* **What nobody sees is not made.** `blender/seen.py` leaves out faces from which no ray gets away in a direction somebody can look
  from: backs on walls, undersides, joints. Four-cornered faces that are not flat are tested as two triangles, else a bumpy skin hides itself.
  The answers are kept in `textures/generated/seen/`. A new kit that hangs on a wall or in the air belongs into `WALL` or `HANG` there.
* **Round things by size and distance.** `tube` and `lathe` choose their sides so that they are nowhere more than about 1 mm (level 0),
  8 mm (level 1) or 3 cm (level 2) off, and the lighter levels leave out what is smaller than a pixel where they begin.
* **Soft edges**: `add(crease=)`, `skin`, `pad`, `slab` and `rounded` in `meshkit.py`: smooth, with an edge only where two faces meet steeply.
  Use them instead of `box` for pressed sheet, plastic, cushions and cast iron.
* **Boxes that cross are never flush**: each is up to 2 mm larger than asked, in turns, so that no two faces lie in one plane and flicker.
* The cars' far level is a wrapped hull of 600 to 1900 triangles, with separate wheels; the near one has see-through windows and seats.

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

## Airports (2026-12-29)

`scripts/airport.py` (stable way in, contract 1) -> `scripts/airport_plan.py` (the plan, no Blender) -> one Blender per block of 130 m
(`blender/airport_build.py`) -> the same package as `scripts/district.py`. For the user: docs/airports.md.

* Files: `airport_textures.py` (pictures), `airport_materials.py` (`extend(M, code)`), `aircraft_kits.py`, `airport_kits.py` (machines, bridge,
  masts, signs), `airport_halls.py` (buildings on any outline: `house(spec, M, lod)`). Nothing in the files of the towns changed.
* Footprints follow the aprons and the grounds of the buildings; runways and the taxiways between them belong to the tiler.
* `Plan` takes ground with `Taken` (20 m grid); a piece is only put where `free()` says so. Lanes are cut into the apron, stands must reach one.
* Long terminals and garages are cut in stretches along their axis (`sections`), so that a block stays under a few million triangles. The cut
  faces are not drawn. Interiors: one level simpler than the walls beyond 7 m from the glass, and none after the second level.
* Fronts of hangars over 95 m have several doors. From the third level on a dark plane stands behind an open door: the hall is not there.
* Lamps carry the labels of the tileset (`light_group` "airport/<code>/apron", "obstruction/airport", `light_hours`, `light_beam`).
* Lessons: mitred buffers of large unions can hang for minutes, close gaps locally; names of materials starting with "Machine_" get chipped
  paint; two-sided faces in one plane render black.
* A floodlight's lens must look down and outwards (counter-clockwise seen from below): Iris lights the ground the way the lenses face.
* Tunnels under an apron do not cut it. What a long wall looks at is asked every 20 m, not once. Rows keep off the way out behind the gates.
* Seville: 59 buildings, 68 stands, 99 blocks, 4 minutes on 4 cores. Barajas Terminal 4: 84 stands, 45 bridges, 66 blocks.

## Godot notes
* glTF is Y-up, metres. Local origin = region centre; each object carries
  `origin_utm_epsg25830` (and `catastro_ref/year/use`) in glTF *extras* → in Godot they
  appear as node metadata, so you can place the block in your tileset coordinates
  (x_utm = origin_x + local_x, y_utm = origin_y − local_z after the Y-up conversion).
* Materials are plain metallic-roughness PBR (base colour × factor, roughness texture,
  OpenGL normal maps) – they import as StandardMaterial3D without changes.
* Glass is opaque, dark and reflective (no transmission) – cheap and reads well.
* Set `godot/procedural_buildings_import.gd` as the GLB's *Import Script* to get the LOD
  visibility ranges, and **disable Godot's automatic mesh LOD generation** (Import dock → Meshes →
  Generate LODs). Left on, it decimates the building meshes into holes and swimming textures. Foliage uses alpha scissor (MASK), double-sided.
  Import with a real renderer, not `--headless` (see revision 6). `godot/huelva_demo/` is a
  ready-made test project.
* Lamp glass has a weak emission so lanterns read at night.
* Heights: local z = orthometric height − z0 (`origin_utm_epsg25830[2]`), from the same DEM
  as the tileset, so the block drops onto the Godot terrain at y_world = z0 + local_y.
  The site terrain only covers the selection box; it ends with a 1 m skirt (diorama edge).
* `Site_Context` is preview context – drop it if the real city is generated around.

## Damaged and collapsed buildings (`scripts/damage.py`)
* Works on the finished block GLB (walls and roofs = shell, window kits = pieces), so nothing in `blender/` has to know about it, and a change
  of `damage.py` does not rebuild the blocks. About 1 s per version and core; `scripts/district.py` keeps them by a stamp of the block and the script.
* A state is a field over space (below 0 = gone). Triangles near its edge are cut small first (`EDGE`), and the edge follows noise plus steps of
  masonry courses, so that it reads as broken brick. Small islands that nothing holds are dropped (`loose`).
* The hole goes to the side with most windows and balconies (`face_street`): on blind party walls nobody saw it.
* Rubble stays on the building's plot and up to 2.7 m of pavement, and keeps out of the neighbours: the roads belong to the user's traffic.
* All levels up to 180 m have their own version; the fourth level (500 m and more) shows the third.
* Party walls of the neighbours are only plain walls where the neighbour's own model has them; behind a collapsed building they show without plaster detail.
* New `Damage_*` materials need a rule in `blender/surfaces.py` (tests/test_damage.py checks it).

## Known limitations
* Landmarks follow their outline, kind and mapped heights, not their real architecture.
* Stairs follow a smoothed 5 m height model: their number of steps is plausible, not surveyed.
* A window that looks into a slot under 80 cm between two parts is reported as walled up.
* Facade runs come from cleaned catastro edges; very short runs (< 1.7 m) get no windows.
* Parts of neighbouring buildings outside the selection are treated as present (their
  walls are not generated, so party walls show as medianeras) – correct for a full city run.
* Floor heights are generic (3.3 / 3.9 m ground floor, 2.95 m upper floors); catastro has
  no heights.
* LOD0 building meshes are large (flat-shaded, booleans); props and trees are instanced.

## Ideas / next steps
* Lowered curbs (vados) at crossings, give-way/stop lines and lane arrows at junctions, SER
  parking bay colours, parked cars, traffic signs from OSM `traffic_sign`.
* **More optimisation**: facade plants as instances too, merge flat-colour materials into an
  atlas, KTX2/Basis textures once Godot supports them in glTF, MultiMesh conversion of the
  prop instances in the import script, per-tile merging of LOD2 buildings, impostors for trees
  beyond 400 m.
* Use `cat_dwellings` / `cat_units` to estimate bay widths and number of doors.
* Read OSM `building:levels`, `roof:shape`, shop tags (OSM shop names → sign text).
* Corner chamfers (chaflanes) in Ensanche-style blocks,
  roof terraces with pergolas.
* Straight-skeleton roofs for concave footprints (bpypolyskel-like) instead of the flat
  fallback.
* Run per catastro tile in batch to fill the whole Barajas tileset database.
