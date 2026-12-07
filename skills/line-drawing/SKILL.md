---
name: line-drawing
description: Flat-pack-manual (IKEA-style) line drawings of STL parts and assemblies by ray casting - outlines and fold lines found from the geometry, plain white faces, fitted parts greyer and hardware darker, smooth lines - in a few seconds, no Blender. Use for a cleaner, more beautiful picture of a part or an assembly step than a shaded render, and for assembly instructions.
---

# line-drawing

`scripts/lineart.py`: an orthographic camera fires a ray per pixel through trimesh's embree backend (`embreex`, about
4 million rays in 0.6 s) and records which part and face each ray hit, and where. A part takes 4–9 s.

- **The lines are found, not guessed from shading.**
  - **Outline:** where the hit part changes, where a part meets the background, or where one surface lies in front of
    another (the two hit points are off each other's planes).
  - **Fold:** a thinner line where two faces of one part meet at more than 32°.
  - Outlines are heavier than folds, as in a flat-pack manual. Curved faces tessellated finer than 32° get no lines.
- **Faces are plain white,** with a little light from the upper left.
  - Tones: `"new"` for the parts this step adds, `"fitted"` (a shade greyer) for parts from earlier steps, `"hardware"`
    (darker still) for screws, nuts and inserts. A float 0..1 sets the grey directly.
- **Drawn at 2× and scaled down,** so the lines come out smooth.

```python
from lineart import draw
d = draw([(arch, "new"), (bracket, "fitted"), (screw, "hardware")],
         view=(1, -1.2, 0.9),            # from the scene toward the camera
         mm_per_px=0.25,                 # same number = same scale across pictures (else width=1400 px)
         background=(1, 1, 1))           # None: transparent round the parts
d.image.save("step.png")
xy = d.project(points)                  # world mm -> pixels in d.image: place arrows and callouts exactly
```

Quick look at one STL: `uv run lineart.py part.stl out.png`.

## Pictures that read like a manual

- **Explode the hardware** along its axis, out of its hole, and draw a dashed line from the hole to the screw's tip
  (`d.project` gives both ends). Hidden screws are invisible.
- **A detail circle:** draw again with `window=(point, radius_mm)` and a smaller `mm_per_px`. That gives the disc round
  the point at the larger scale; put it beside the picture, joined to a small circle at `d.project(point)`.
- **A page** (matplotlib, A4 in real millimetres: `figsize=(210/25.4, 297/25.4)`, axes 0..210 × 0..297):
  - a big step number;
  - the picture via `imshow` with an `extent` in mm;
  - a rounded box with the step's screws drawn at 1:1 (their side outlines in mm) and their counts ("4×");
  - arrows from `d.project`.
- Keep words out of the picture. The page shows each step; the part doc says why.

This is the beauty pass. Shaded, labelled renders for agreeing on names (`blender-render`) and sections for gaps in mm
(`print-part`) still do their own jobs.
