---
title: Business district
hide: [toc]
---

# Business district

Office towers with four kinds of curtain wall over tall lobbies, a four-lane avenue, a paved plaza with a steel sculpture, granite seats and young trees.

<div class="viewer" data-styles="../assets/styles.json" data-style="business"></div>

<div class="photos" markdown>

![Business district: from above](../photos/business_aerial.jpg){ loading=lazy }
![Business district: down the street](../photos/business_street.jpg){ loading=lazy }
![Business district: at the corner](../photos/business_corner.jpg){ loading=lazy }

</div>


## What is in this model

| | |
|---|---:|
| Buildings | 4 |
| Windows, doors and shopfronts cut into the walls | 0 |
| Pieces on the façades and roofs | 2,451 |
| Different kinds of piece | 82 |
| Triangles in the web model | 1,984,085 |
| Download size of the web model | 28.4 MB |

## Build it

```bash
python scripts/generate.py business            # the same model as above
python scripts/generate.py business --seed 7   # another one of the same kind
```

Everything that makes this style is in [`styles/business.json`](https://github.com/Sanmopre/blender_procedural_generation/blob/main/styles/business.json);
[Make your own style](../make-a-style.md) explains the file. For Godot, use `out/business.glb`: it has three levels of detail and
full-size textures. The model on this page is a light copy with the closest level only.
