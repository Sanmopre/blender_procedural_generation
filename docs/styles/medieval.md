---
title: Medieval old town
hide: [toc]
---

# Medieval old town

Half-timbered gabled houses shoulder to shoulder around a market square with a fountain, cobbles, hanging signs, window boxes and lanterns.

<div class="viewer" data-styles="../assets/styles.json" data-style="medieval"></div>

<div class="photos" markdown>

![Medieval old town: from above](../photos/medieval_aerial.jpg){ loading=lazy }
![Medieval old town: down the street](../photos/medieval_street.jpg){ loading=lazy }
![Medieval old town: at the corner](../photos/medieval_corner.jpg){ loading=lazy }

</div>


## What is in this model

| | |
|---|---:|
| Buildings | 10 |
| Windows, doors and shopfronts cut into the walls | 244 |
| Pieces on the façades and roofs | 2,016 |
| Different kinds of piece | 289 |
| Triangles in the web model | 930,072 |
| Download size of the web model | 28.9 MB |

## Build it

```bash
python scripts/generate.py medieval            # the same model as above
python scripts/generate.py medieval --seed 7   # another one of the same kind
```

Everything that makes this style is in [`styles/medieval.json`](https://github.com/Sanmopre/blender_procedural_generation/blob/main/styles/medieval.json);
[Make your own style](../make-a-style.md) explains the file. For Godot, use `out/medieval.glb`: it has three levels of detail and
full-size textures. The model on this page is a light copy with the closest level only.
