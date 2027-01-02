---
title: Industrial estate
hide: [toc]
---

# Industrial estate

A logistics shed with loading docks and lorries, a brick factory with a sawtooth roof and chimney, silos with a pipe rack, a container yard behind chain-link fences.

<div class="viewer" data-styles="../assets/styles.json" data-style="industrial"></div>

<div class="photos" markdown>

![Industrial estate: from above](../photos/industrial_aerial.jpg){ loading=lazy }
![Industrial estate: down the street](../photos/industrial_street.jpg){ loading=lazy }
![Industrial estate: at the corner](../photos/industrial_corner.jpg){ loading=lazy }

</div>


## What is in this model

| | |
|---|---:|
| Buildings | 3 |
| Windows, doors and shopfronts cut into the walls | 83 |
| Pieces on the façades and roofs | 541 |
| Different kinds of piece | 79 |
| Triangles in the web model | 944,305 |
| Download size of the web model | 29.7 MB |

## Build it

```bash
python scripts/generate.py industrial            # the same model as above
python scripts/generate.py industrial --seed 7   # another one of the same kind
```

Everything that makes this style is in [`styles/industrial.json`](https://github.com/Sanmopre/blender_procedural_generation/blob/main/styles/industrial.json);
[Make your own style](../make-a-style.md) explains the file. For Godot, use `out/industrial.glb`: it has three levels of detail and
full-size textures. The model on this page is a light copy with the closest level only.
