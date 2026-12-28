# Mix styles on a map

Draw zones on a map, give each one a style, and choose how much the change from one to the next is noticed. The generator then
builds the whole area at once: around a border, buildings of both types stand side by side, fewer of each the deeper you go into
the other zone.

<div class="photos" markdown>

![A hard border: one style ends where the next one starts](photos/zones_hard.jpg){ loading=lazy }
![A wide transition: buildings of both types share the streets around the border](photos/zones_wide.jpg){ loading=lazy }

</div>

Both photos show the same invented town, with a suburb, an urban area and a business district from left to right. The first one has a hard border, the
second one a 130 m transition.

It works on real places too. This is the centre of Huelva with its own streets and footprints, half of it marked as a
business district with a 70 m transition:

![The old centre of Huelva next to an invented business district](photos/zones_huelva.jpg){ loading=lazy }

## Drawing the zones

The map is the **Area types** tab of atlas, the web app of
[spain_tileset_generator](https://github.com/Sanmopre/spain_tileset_generator), where areas are also downloaded and generated.
Draw a rectangle or a polygon, pick its type, and move the two sliders. The buildings on the map change colour as you go, and
each one gets exactly the type that the map shows. Any GeoJSON editor works too:

```json
{
  "type": "FeatureCollection",
  "style_defaults": {"style": "urban", "transition_m": 80, "mix": 1.0},
  "features": [{
    "type": "Feature",
    "properties": {"name": "New offices", "style": "business", "transition_m": 120, "mix": 0.6},
    "geometry": {"type": "Polygon", "coordinates": [[[-6.951, 37.256], [-6.948, 37.256], [-6.948, 37.258], [-6.951, 37.256]]]}
  }]
}
```

| Setting | What it does |
|---|---|
| `style` | A file of `styles/`, without `.json`. In `style_defaults`: the type outside every zone. |
| `transition_m` | Width of the band around the border where both types appear, half on each side. 0 is a hard border. |
| `mix` | How much of that band takes part. 1: half and half at the border. 0: a hard border. |
| `heights` | `"data"` keeps the floors of the source. `"style"` takes them from the style, and evens them out inside the transition. |
| `lang` | Only in `style_defaults`: one language for all the signs. |

Where zones overlap, the later one is on top, and the border belongs to it.

## Building with zones

Give the same file to both preparation steps:

```bash
python scripts/prep.py data/huelva_center.json 60 town.json --osm data/osm_huelva.json --zones zones.geojson
python scripts/prep_site.py town.json data/huelva_center.json data/osm_huelva.json dem.tif site_town.json --zones zones.geojson
python blender/build.py -- town.json out/town
```

To try styles next to each other without any map data, build the invented town:

```bash
python scripts/mixed_town.py my_mix --zones suburb,urban,business --transition 90 --mix 0.6 --build
```

## What follows the zones

- **Buildings**: each one takes one style, from its own reference. The same building always gets the same style, also when the
  area is generated again or in pieces.
- **Streets**: a stretch between two crossings has one paving, so the ground never changes in the middle of a block. Street
  furniture, parked cars and café tables follow the same choice.
- **Yards**: the ground around a building goes with that building, such as a lawn with a hedge around a family house.
