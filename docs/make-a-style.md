# Make your own style

A style is one JSON file in [`styles/`](https://github.com/Sanmopre/blender_procedural_generation/tree/main/styles). Copy the one that is
closest to what you want, change its `name`, and try it with a quick, rough photo:

```bash
cp styles/suburb.json styles/my_town.json    # and set "name": "my_town" in it
python scripts/generate.py my_town --draft
```

| Part of the file | What it decides |
|---|---|
| `title`, `about` | The words on these pages. |
| `seed` | Another number gives another town of the same kind. |
| `buildings` | Which families of building are used and how often, wall and roof materials, shop language, street names. `flags`: what public buildings fly (`spain`, `andalusia`, `eu`); without it Spain and the EU, or only the EU where the language is not Spanish. `trades`: how common each kind of shop is, for example `{"pub": 9, "electronics": 0}`; the others keep their usual share. The kinds are listed in `scripts/shops.py`. |
| `street` | Pavement width, parked cars (`cars`: the share of the parking spaces that is taken; the driving lanes always stay empty, for traffic of your own), wear of the ground (`wear`: 0 leaves it as new, 1 is an ordinary town, 1.5 a neglected one: tyre marks, stains, patches, cracks, worn paint, weeds, chipped kerbs and sunken paving), people (`people`: how many walk or stand per 100 m² of pavement; 1 when left out, 0 for none), traffic lights, tall road lights along roads with at least 5 m of lanes and parking (`skip` 13 leaves them out), café tables, awnings, which street furniture is left out, and the [trees](#trees). `clutter`: how much everyday clutter there is, 1 for an ordinary city street and 0 for none: `bikes`, `mopeds`, `scooters` (shared electric ones), `deliveries` (parcels, crates, kegs, butane bottles), `works` (open pits with fences, skips), `scaffold`, `graffiti`, `bills` (posters), and, 0 when left out, `cables` (wires from front to front), `poles` (utility poles with wires), `columns` (advertising columns). A single number sets them all. |
| `look` | Another surface for a class of ground, such as cobbles in place of asphalt. |
| `layout` | The two streets, and what stands on each of the four corners. |
| `shots` | Camera, target and lens of the photos and of the camera buttons in the viewer. |

## Trees

`street.trees` lists the species along the pavements and `street.square_trees` the ones on paved squares. A species that is
named twice is planted twice as often, and each street keeps to one of them. Without a list the generator plants plane, hackberry,
pagoda tree and lime. Yards have their own list (`street.yard.species`), and so has every group of trees in a layout.

| Where | Species |
|---|---|
| Streets, squares, gardens | `plane`, `lime`, `hackberry`, `sophora`, `jacaranda`, `orange`, `privet` |
| Parks, gardens and countryside | `oak`, `holm`, `birch`, `fruit`, `olive`, `pine`, `fir`, `cypress` |
| Sea front | `palm` |

The first row also has narrow forms with a high crown, as the pruned trees of real streets. The generator takes the form that has
room between the facade and the road: no crown grows into a wall, and one that reaches over a lane starts at 3.4 m or higher.
Another species is one line in `scripts/tree_table.py` and a leaf in `scripts/foliage.py`.

## Building families

| Family | What it is |
|---|---|
| `andaluz`, `regional`, `eclectic`, `civic`, `block`, `modern` | Spanish town houses, from tiled patios to 1970s flats |
| `loft` | Brick warehouse turned flats: multi-pane windows, fire escapes, shops |
| `condo` | Recent flats with glass balconies and a planted penthouse |
| `tower` | Office tower with one of four skins: `glass`, `fins`, `bands`, `grid` |
| `house` | Detached family house: siding, sash windows, porch, garage |
| `cottage` | Stone village house with small windows and climbers |
| `timber` | Half-timbered town house |
| `church` | Nave with buttresses, bell tower with a clock |
| `barn`, `shed`, `factory` | Farm, logistics and brick industry buildings |
| `medit`, `resort` | White seaside house, seaside hotel |

A family is a function in `scripts/families.py`. It decides where openings, mouldings and pieces go on one stretch of wall. The
pieces themselves are modelled in `blender/world_kits.py` and `blender/facade_kits.py`.

## Buildings of a real place

A footprint from a map says nothing about architecture, so `buildings.real` lists rules from size to family. The first rule that
fits a building decides. A style needs them to be used in [a zone on a map](area-types.md).

```json
"real": [
  {"area": [0, 30], "families": {"house": 1}, "height": [1, 1]},
  {"area": [30, 330], "floors": [0, 3], "simple": true, "families": {"house": 1}, "height": [2, 2], "any": {"roof_mat": [2, 3, 4]}},
  {"families": {"modern": 1, "condo": 1}, "height": [2, 3]}
]
```

| Key | Meaning |
|---|---|
| `area`, `floors`, `simple` | Which buildings the rule is for: ground area in m², floors, and whether the outline is simple. |
| `families` | Families and how often each one is used. |
| `height` | Fewest and most floors, for zones with `"heights": "style"`. |
| `all`, `any` | Fixed properties, and lists to pick one value from. |

`street.yard` is the ground around those buildings: its surface class, the fence, and the trees.

## The layout

Every corner (`ne`, `nw`, `sw`, `se`) has its own axes: `u` runs along the first street and `v` along the second one, both in
metres and both away from the crossing. A corner can have:

```json
{
  "buildings": [{"family": "loft", "parts": [[0, 0, 16, 14, 6], [16, 0, 27, 12, 4]]}],
  "surfaces":  [{"cls": "lawn", "box": [1, 15, 20, 26]}],
  "things":    [{"kit": "fountain", "at": [8, 20], "yaw": 90}],
  "trees":     [{"box": [1, 15, 20, 26], "species": ["oak", "birch"], "step": 6}],
  "fences":    [{"kit": "picket_fence", "pts": [[0, 15], [20, 15]], "L": 2.0}]
}
```

`parts` are boxes `[u0, v0, u1, v1, floors]`. A part can end with `{"role": "porch", "pitch": 45}` to shape its roof.
For a family house or a cottage with its whole garden, `"house": {…}` or `"cottage": {…}` is enough.
The full list of options is at the top of `scripts/places.py`.

!!! tip "Check the log after a build"
    Read these three lines: `pieces that still cut each other`, `buildings with missing walls` and
    `buildings with walled-up openings`. All three should say `none`.
