---
title: Andalusian city centre
hide: [toc]
---

# Andalusian city centre

Pedestrian streets with fan-laid setts, lime-washed and brick houses from 1900 to today, glazed bays, wrought iron, tiled dados, café terraces and shade sails.

<div class="viewer" data-styles="../assets/styles.json" data-style="andalusian"></div>

<div class="photos" markdown>

![Andalusian city centre: from above](../photos/andalusian_aerial.jpg){ loading=lazy }
![Andalusian city centre: down the street](../photos/andalusian_street.jpg){ loading=lazy }
![Andalusian city centre: at the corner](../photos/andalusian_corner.jpg){ loading=lazy }

</div>


## What is in this model

| | |
|---|---:|
| Buildings | 7 |
| Windows, doors and shopfronts cut into the walls | 280 |
| Pieces on the façades and roofs | 1,788 |
| Different kinds of piece | 294 |
| Triangles in the web model | 1,183,757 |
| Download size of the web model | 20.0 MB |

## Build it

```bash
python scripts/generate.py andalusian            # the same model as above
python scripts/generate.py andalusian --seed 7   # another one of the same kind
```

Everything that makes this style is in [`styles/andalusian.json`](https://github.com/Sanmopre/blender_procedural_generation/blob/main/styles/andalusian.json);
[Make your own style](../make-a-style.md) explains the file. For Godot, use `out/andalusian.glb`: it has three levels of detail and
full-size textures. The model on this page is a light copy with the closest level only.
