---
title: Models
hide: [navigation, toc]
---

# Eight kinds of town, one generator { .front }

<div class="viewer viewer-front" data-styles="assets/styles.json" data-style="andalusian" data-picker></div>

## One command per style

Each model is a small sample: one street crossing and the buildings on its corners, enough to judge the style. The same
rules fill larger layouts and real places.

```bash
python scripts/generate.py suburb            # layout, buildings, streets, Blender, GLB, photos, web model
python scripts/generate.py suburb --seed 7   # another suburb
python scripts/generate.py all               # every style
```

- [Make your own style](make-a-style.md): what goes in a style file.
- [How it works](how-it-works.md): from the style file to the model, and how pieces are kept from cutting into each other.
- [Credits](credits.md): the free textures and models used.
