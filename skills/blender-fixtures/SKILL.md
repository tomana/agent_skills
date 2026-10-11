---
name: blender-fixtures
description: Model 3D-printable fixtures headlessly with Blender's Python API (bpy) and export STL in millimetres. Use when building fixture geometry from a parametric Python script inside Blender rather than with trimesh (print-part). To turn the STL into printable G-code, see the bambu-k1max-slicing skill.
compatibility: macOS with Blender 5.x at /Applications/Blender.app. No pip installs — bpy ships inside Blender and is driven via `Blender --background --python`.
---

# Blender fixtures

Parametric fixtures are described as small Python scripts that run **inside**
Blender in background mode. There is no separate `bpy` to `pip install`; you
always invoke Blender's bundled interpreter:

```bash
/Applications/Blender.app/Contents/MacOS/Blender --background --python <script.py> -- <args>
```

Everything after `--` is passed to the script (Blender ignores it).

## The one rule that bites: units are millimetres

BambuStudio reads an STL as **millimetres**, and Blender's default unit is the
metre. If you model a "40 unit" cube in metres and export it, the slicer sees a
0.04 mm part and reports *"No layers were detected."* So: **model at 1 Blender
unit == 1 mm.** The helpers below assume this, and the exporter writes it 1:1.

## Shared helpers

[`scripts/_bootstrap.py`](scripts/_bootstrap.py) is the shared module every
model script imports. It gives you `new_scene()`, `box()`, `cylinder()`,
`cone()`, `icosphere()`, `wireframe()`, `boolean()` and `export_stl()` — all in
millimetres, all leaving the built object active and selected. Keep geometry
logic thin; a model script should read as a parts list, not a mesh-editing
tutorial.

`cone()` is the one with a surprise: Blender's cone primitive is centred on its
own origin, so the helper shifts the mesh to put the **base** at `location`
with the tip `height` further along the object's local +Z. Pass `rotation` to
aim it.

A model script locates the helper relative to its own file, so it runs from any
working directory:

```python
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _bootstrap import new_scene, box, cylinder, boolean, export_stl
```

## Worked example

[`scripts/plate_20x20.py`](scripts/plate_20x20.py) builds a 20×20 mm plate of
configurable height and exports it — the smallest useful print:

```bash
/Applications/Blender.app/Contents/MacOS/Blender --background \
  --python skills/blender-fixtures/scripts/plate_20x20.py \
  -- --height 5 --out tmp/plate_20x20.stl
```

Copy it as the starting point for a new part. Booleans (holes, pockets) use the
`boolean(target, tool)` helper with the EXACT solver so thin walls survive.

## Check the STL before you slice it

[`scripts/check_stl.py`](scripts/check_stl.py) re-imports an exported STL and
prints its bounding box, its Z extent (is it actually sitting on the bed?) and
its **non-manifold edge count**. Non-manifold edges are what make BambuStudio
bail out with `return_code -100`, and they take two seconds to find here versus
a minute of failed slicing:

```bash
/Applications/Blender.app/Contents/MacOS/Blender --background \
  --python skills/blender-fixtures/scripts/check_stl.py \
  -- tmp/part.stl --png tmp/part.png     # --png also renders a preview
```

It prints `CHECK_OK`, or `CHECK_BAD <n>` with the per-object breakdown.

**The usual cause is coplanar faces between a boolean tool and its target.**
Always make the tool *interpenetrate*: a pocket cutter should overshoot the
surface it enters, and a part unioned onto a base should sink into it rather
than butt against it. Cut faces that land exactly on an existing face are the
bug, not the solver.

## Where output goes

STL/3MF/G-code are **generated artifacts and are never committed** — the repo
`.gitignore` sends them to `tmp/` at the repo root. Only the scripts that
*generate* geometry are versioned. Preview an STL by opening it in Blender, or
slice it and open the resulting `.gcode` (BambuStudio previews G-code on
double-click).

## macOS permissions

Blender is downloaded, so Gatekeeper quarantines it. Headless CLI use works
regardless, but launching the GUI may be blocked until the quarantine flag is
cleared — see [`docs/SETUP_MACOS.md`](../../docs/SETUP_MACOS.md).
