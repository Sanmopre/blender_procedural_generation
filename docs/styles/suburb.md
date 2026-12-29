---
title: Suburban zone
hide: [toc]
---

# Suburban zone

Detached family houses in timber siding and stone, with porches, garages and drives; gardens with pools, sheds, swings and barbecues behind board fences, hedges and picket fences.

<div class="viewer" data-styles="../assets/styles.json" data-style="suburb"></div>

<div class="photos" markdown>

![Suburban zone: from above](../photos/suburb_aerial.jpg){ loading=lazy }
![Suburban zone: down the street](../photos/suburb_street.jpg){ loading=lazy }
![Suburban zone: at the corner](../photos/suburb_corner.jpg){ loading=lazy }

</div>


## What is in this model

| | |
|---|---:|
| Buildings | 4 |
| Windows, doors and shopfronts cut into the walls | 74 |
| Pieces on the façades and roofs | 556 |
| Different kinds of piece | 89 |
| Triangles in the web model | 591,692 |
| Download size of the web model | 23.0 MB |

## Build it

```bash
python scripts/generate.py suburb            # the same model as above
python scripts/generate.py suburb --seed 7   # another one of the same kind
```

Everything that makes this style is in [`styles/suburb.json`](https://github.com/Sanmopre/blender_procedural_generation/blob/main/styles/suburb.json);
[Make your own style](../make-a-style.md) explains the file. For Godot, use `out/suburb.glb`: it has three levels of detail and
full-size textures. The model on this page is a light copy with the closest level only.
