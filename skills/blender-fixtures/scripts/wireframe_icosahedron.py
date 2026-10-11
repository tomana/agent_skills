"""Wireframe icosahedron — a 20-face icosahedron whose edges are printed as
solid struts (via Blender's Wireframe modifier).

Run headless:
    /Applications/Blender.app/Contents/MacOS/Blender --background \
        --python skills/blender-fixtures/scripts/wireframe_icosahedron.py \
        -- --radius 20 --thickness 1.5 --out tmp/wire_ico.stl

All dimensions in millimetres (1 Blender unit == 1 mm).
`--radius` is the circumradius, so the part spans ~2*radius across.
"""
from __future__ import annotations

import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _bootstrap import (  # noqa: E402
    new_scene, icosphere, orient_face_down, wireframe, drop_to_bed, export_stl,
)


def build(radius=20.0, thickness=3.0):
    new_scene()
    obj = icosphere(radius, subdivisions=1, name="wire_ico")
    orient_face_down(obj, face_index=0)  # rest flat on a triangular face
    wireframe(obj, thickness)
    return drop_to_bed(obj)


def _parse_argv():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--radius", type=float, default=20.0, help="circumradius in mm")
    p.add_argument("--thickness", type=float, default=3.0, help="strut thickness in mm")
    p.add_argument("--out", default="tmp/wire_ico.stl")
    return p.parse_args(argv)


if __name__ == "__main__":
    a = _parse_argv()
    obj = build(a.radius, a.thickness)
    export_stl(a.out, obj)
