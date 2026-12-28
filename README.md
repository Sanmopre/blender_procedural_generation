# Procedural towns for Blender and Godot

Generates detailed pieces of town with Geometry Nodes and exports them as GLB with three levels of detail. Eight styles are
ready to use: Andalusian city centre, urban area, business district, suburban zone, village, medieval old town, industrial
estate and seaside promenade. It can also rebuild real places from cadastre and OpenStreetMap data.

```bash
pip install -r requirements.txt bpy
python scripts/assets.py && python scripts/make_textures.py    # free CC0 textures and models
(cd web && npm install)                                        # only for the web models
python scripts/generate.py suburb                              # or any other style, or "all"
```

The documentation shows a 3D model of every style in the browser:

```bash
pip install -r docs/requirements.txt
mkdocs serve
```

- Styles: `styles/*.json`, explained in `docs/make-a-style.md`
- Several styles in one place, with transitions between them: `docs/area-types.md`
- How it works: `docs/how-it-works.md`; design notes of every revision: `generation.md`
- Credits: `CREDITS.md`
