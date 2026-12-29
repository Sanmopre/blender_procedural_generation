# Procedural towns for Blender and Godot

Generates detailed pieces of town with Geometry Nodes and exports them as GLB with several levels of detail. Eight styles are
ready to use: Andalusian city centre, urban area, business district, suburban zone, village, medieval old town, industrial
estate and seaside promenade. It can also rebuild real places from cadastre and OpenStreetMap data, up to whole cities.

```bash
pip install -r requirements.txt bpy
python scripts/assets.py && python scripts/make_textures.py    # free CC0 textures and models
(cd web && npm install)                                        # only for the web models
python scripts/generate.py suburb                              # or any other style, or "all"
```

The documentation shows a 3D model of every style in the browser:

```bash
git submodule update --init submodules/talos-style             # the look of the site
pip install -r docs/requirements.txt
mkdocs serve
```

Its colours, font and glass are [talos-style](https://github.com/Sanmopre/talos-style). `.github/workflows/style.yml` takes over a new
version of it once a day. What only this site has, such as the 3D viewer, is in `docs/assets/site.css` and uses the variables of the style.

- Styles: `styles/*.json`, explained in `docs/make-a-style.md`
- Airports of real places: `docs/airports.md`
- Several styles in one place, with transitions between them: `docs/area-types.md`
- Checks, and pictures before and after a change: `python -m pytest tests`, `python tests/looks.py`, explained in `docs/how-it-works.md`
- How it works: `docs/how-it-works.md`; design notes of every revision: `generation.md`
- Credits: `CREDITS.md`
