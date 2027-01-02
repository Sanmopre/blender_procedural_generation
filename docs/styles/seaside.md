---
title: Seaside promenade
hide: [toc]
---

# Seaside promenade

A hotel and white houses with blue and green woodwork on a palm-lined promenade; thatched parasols, a beach bar, a lifeguard tower and fishing boats on the sand.

<div class="viewer" data-styles="../assets/styles.json" data-style="seaside"></div>

<div class="photos" markdown>

![Seaside promenade: from above](../photos/seaside_aerial.jpg){ loading=lazy }
![Seaside promenade: down the street](../photos/seaside_street.jpg){ loading=lazy }
![Seaside promenade: at the corner](../photos/seaside_corner.jpg){ loading=lazy }

</div>


## What is in this model

| | |
|---|---:|
| Buildings | 5 |
| Windows, doors and shopfronts cut into the walls | 165 |
| Pieces on the façades and roofs | 962 |
| Different kinds of piece | 217 |
| Triangles in the web model | 1,401,341 |
| Download size of the web model | 35.6 MB |

## Build it

```bash
python scripts/generate.py seaside            # the same model as above
python scripts/generate.py seaside --seed 7   # another one of the same kind
```

Everything that makes this style is in [`styles/seaside.json`](https://github.com/Sanmopre/blender_procedural_generation/blob/main/styles/seaside.json);
[Make your own style](../make-a-style.md) explains the file. For Godot, use `out/seaside.glb`: it has three levels of detail and
full-size textures. The model on this page is a light copy with the closest level only.
