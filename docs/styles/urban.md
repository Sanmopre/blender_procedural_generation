---
title: Urban area
hide: [toc]
---

# Urban area

Dense city blocks: brick lofts with fire escapes and water towers next to recent flats with glass balconies, traffic lights, parked cars, a pocket park with a food truck.

<div class="viewer" data-styles="../assets/styles.json" data-style="urban"></div>

<div class="photos" markdown>

![Urban area: from above](../photos/urban_aerial.jpg){ loading=lazy }
![Urban area: down the street](../photos/urban_street.jpg){ loading=lazy }
![Urban area: at the corner](../photos/urban_corner.jpg){ loading=lazy }

</div>


## What is in this model

| | |
|---|---:|
| Buildings | 4 |
| Windows, doors and shopfronts cut into the walls | 415 |
| Pieces on the façades and roofs | 1,905 |
| Different kinds of piece | 184 |
| Triangles in the web model | 1,227,246 |
| Download size of the web model | 21.2 MB |

## Build it

```bash
python scripts/generate.py urban            # the same model as above
python scripts/generate.py urban --seed 7   # another one of the same kind
```

Everything that makes this style is in [`styles/urban.json`](https://github.com/Sanmopre/blender_procedural_generation/blob/main/styles/urban.json);
[Make your own style](../make-a-style.md) explains the file. For Godot, use `out/urban.glb`: it has three levels of detail and
full-size textures. The model on this page is a light copy with the closest level only.
