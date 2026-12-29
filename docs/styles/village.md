---
title: Village
hide: [toc]
---

# Village

Stone cottages under slate and thatch, a church with its graveyard, a timber-framed inn, a barn, a green with a well and an oak, dry-stone walls, vegetable plots and sheep.

<div class="viewer" data-styles="../assets/styles.json" data-style="village"></div>

<div class="photos" markdown>

![Village: from above](../photos/village_aerial.jpg){ loading=lazy }
![Village: down the street](../photos/village_street.jpg){ loading=lazy }
![Village: at the corner](../photos/village_corner.jpg){ loading=lazy }

</div>


## What is in this model

| | |
|---|---:|
| Buildings | 6 |
| Windows, doors and shopfronts cut into the walls | 78 |
| Pieces on the façades and roofs | 533 |
| Different kinds of piece | 142 |
| Triangles in the web model | 1,024,002 |
| Download size of the web model | 25.4 MB |

## Build it

```bash
python scripts/generate.py village            # the same model as above
python scripts/generate.py village --seed 7   # another one of the same kind
```

Everything that makes this style is in [`styles/village.json`](https://github.com/Sanmopre/blender_procedural_generation/blob/main/styles/village.json);
[Make your own style](../make-a-style.md) explains the file. For Godot, use `out/village.glb`: it has three levels of detail and
full-size textures. The model on this page is a light copy with the closest level only.
