# The styles in Godot

Shows the samples of `scripts/generate.py` one at a time, with the cameras of the style files.

```bash
python scripts/generate.py all                       # makes out/<style>.glb
python godot/styles_demo/setup.py                    # copies them here with their import settings
godot --path godot/styles_demo --import              # Godot 4.8, about 2 minutes per style; not --headless
godot --path godot/styles_demo
```

Keys: `1`-`8` style, `Z` `X` `C` from above / street / corner, `E` evening light, right mouse button and `W A S D` to fly.
Photos: `godot --path godot/styles_demo -- --shots=<absolute folder> --styles=suburb,village --views=street`.
