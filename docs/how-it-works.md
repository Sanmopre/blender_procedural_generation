# How it works

```text
styles/<name>.json
   │  scripts/layout.py      two streets, plots, buildings, gardens, things
   │  scripts/prep.py        every façade: openings, mouldings, pieces; roofs (roofs.py), landmarks (landmarks.py)
   │  scripts/prep_site.py   pavements, kerbs, street furniture, cars, trees; stairs and bridges (works.py)
   ▼
blender/build.py             Geometry Nodes, collision check, levels of detail
   ├─ out/<name>.blend, out/<name>.glb     for Blender and Godot
   ├─ out/textures/                        the pictures, one copy for all the models
   ├─ out/<name>_*.png                     photos
   └─ web/optimize.mjs → docs/models/<name>.glb     the light copy on these pages
```

## Nothing cuts into anything else

Before anything is placed, `blender/collisions.py` compares the real shapes of all pieces: balconies, shutters, lamps, plants,
signs, tables, cars, trees. A piece that touches another one is moved a little, and left out if there is no free spot. The build
then checks the result again and names whatever still overlaps.

## Random choices hang on a place

Every random choice is drawn from a key: the seed of the town, the kind of thing, and the place (a building's reference, a square,
a street, a parked car's road). Nothing depends on how many choices were drawn before it, so one more bench in one square leaves the
other squares, the cars and the people as they were, and a town planned again after a change differs only where the change is.
A new kind of thing asks for its own key (`self.key('kind', x, y)` in `street_life.py` and `clutter.py`, `L.key(...)` in a
layout); `tests/test_plans.py` checks that a feature which draws more often leaves the rest alone.

## Mistakes stop the build

The files between the steps have fixed names and types (`scripts/plans.py`). Every step checks what it reads and what it writes, so a
misspelled word stops it and says where it stands, instead of leaving out a balcony:

```text
styles/my_town.json is not right:
  street.balconys: there is no such key
  layout.corners.ne.things[2]: the kit bench has no parameter colour
```

A piece is a name and its parameters, and both are compared with the function that models it. Files are written beside their place and
moved there when they are whole, so a stop never leaves half a file. When a step fails, or Blender does, the exit code is 1, no
model is left behind that looks finished, and the same call goes on where it stopped.

## One copy of every texture

The styles use many of the same materials. `scripts/share_textures.py` takes the pictures out of the models and names each one by
its content, so models that use the same picture point to the same file. The engine then loads it once, however many models are on
screen. `blender/build.py` does it by default (`--one-file` keeps a model in a single file).

## Real places

Layouts can also come from maps. With Spanish cadastre and OpenStreetMap extracts the same rules rebuild an existing town, on its
real terrain. The Huelva data in `data/` is an example, and `run.ps1` shows the steps.

What the map knows is used: heights, roof shapes and colours, courtyards, and what a building is. A roof seen from above (`roof_cover` and `roof_rgb` of a
part: tiles, slate, metal, gravel, concrete... and its colour) is built with that material in that colour. Churches get naves, towers and
domes, markets a high hall with a lantern, town halls and palaces a centre with columns or a balcony, always on the real outline.
They are buildings of the right kind, not copies of the real ones.

On steep ground the doors stand on the pavement and the plinth steps down with the street. Public stairs, bridges and retaining
walls are built where the map and the heights ask for them.

The planners and the build are classes whose `run()` lists the steps in order: `TownPlanner` in `scripts/prep.py`, `SitePlanner` in
`scripts/prep_site.py` and `TownBuilder` in `blender/build.py`. Each step can be called, and tested, by itself.

`scripts/district.py` does it for other programs, such as a tileset pipeline, and for places of any size. The whole place is planned
once: what every building looks like, the pavements, where each tree and bench stands. Then the plan is cut in blocks of about 100 m
(`scripts/blocks.py`), and Blender builds them one by one, several at a time. Each building belongs to one block, and the ground is
cut exactly at the border, so nothing is made twice and there is no seam. After a stop it goes on with the blocks that are missing.
A ring around the detailed part can be built without the closest level of detail, for places that are only seen from some distance.

Each building also gets a **damaged** and a **collapsed** version (`scripts/damage.py`), for programs that simulate explosions. They
are made from the finished model without Blender: the walls are torn open with their real thickness, with rooms, floors and beams
behind, soot above the hole and rubble at the foot. The same building always breaks in the same way. `"states": false` in the
request leaves them out.

Different parts of one place can have different styles: see [Mix styles on a map](area-types.md).

## Things that move

Washing, balcony flags, garlands, wires over the street, fountains, traffic lights and chimneys move or smoke in a client that can do it, such as
Iris. Their materials say so: `moving()` in `blender/materials.py` puts a word and up to four numbers into the glTF material's
`extras.motion` and `extras.motion_values`. The words are explained in the tileset pipeline's
[guide](https://github.com/Sanmopre/spain_tileset_generator/blob/main/docs/guide/moving.md). What hangs needs one thing more: a kit
sets `mk.swing`, a function that gives every point its distance below the line it hangs from. It goes where the coordinates of a
picture would, so hung things have plain colours. Every other program shows them at rest.

## In Godot

`godot/styles_demo` is a small Godot 4.8 project that shows the full models one at a time. The import script
`godot/procedural_buildings_import.gd` turns repeated pieces into MultiMeshes and sets the distances of the levels of detail: four for buildings (they
change at 70, 180 and 500 m), three for trees and street things.
The steps are in the project's README.

## Checking a change

```bash
pip install -r requirements-dev.txt                       # once
python tests/check.py --fix                               # one way to write the code, usual mistakes, types
python -m pytest -n 4 tests                               # a minute, without Blender: every style up to the planned pieces
python tests/looks.py urban hill --out out/before         # before your change
python tests/looks.py urban hill --against out/before     # after it: out/looks/report.html
```

`tests/looks.py` builds the test scenes, stops at what is broken (missing walls, pieces that cut each other, black or pink
pictures, a model without one of its levels of detail) and shows every photo before and now, with the triangles of each level. The
scenes are the eight styles, `hill`, a small invented place on a steep street with a church, a courtyard and a large building, and
`airport`, a small invented airport. The last two go the way of real map data, through `scripts/district.py` and
`scripts/airport.py`, to their GLB.

A different look is reported and never fails: looks change on purpose. GitHub runs the same for every pull request and compares with
the pictures of main, which it renews after every merge (branch `looks`). There is nothing to update by hand.

`python tests/models.py [bench car ...]` photographs the single models, with the triangles of each level of detail and the share that
nobody can see: `out/models/sheet_*.jpg`. `--lod 1` or `--lod 2` shows the lighter levels.

## Installing

- Python 3.13 with `bpy` (Blender as a Python module), `numpy`, `scipy`, `shapely` and `pillow`
- `python scripts/assets.py` downloads the textures and models, `python scripts/make_textures.py` makes the derived ones
- Node 20 or later for the web models: `npm install` in `web/`
- These pages: `git submodule update --init submodules/talos-style` for their look, `pip install -r docs/requirements.txt`, then `mkdocs serve`
