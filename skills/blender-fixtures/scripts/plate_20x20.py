"""Simple 20x20 mm plate with configurable height — a quick print test.

Run headless:
    /Applications/Blender.app/Contents/MacOS/Blender --background \
        --python skills/blender-fixtures/scripts/plate_20x20.py \
        -- --height 5 --out tmp/plate_20x20.stl

All dimensions in millimetres (1 Blender unit == 1 mm).
"""
from __future__ import annotations

import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _bootstrap import new_scene, box, export_stl  # noqa: E402


def build(width=20.0, depth=20.0, height=5.0):
    new_scene()
    # centre the plate on the bed origin, sitting on Z=0
    return box((width, depth, height), location=(0.0, 0.0, height / 2.0), name="plate")


def _parse_argv():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--width", type=float, default=20.0)
    p.add_argument("--depth", type=float, default=20.0)
    p.add_argument("--height", type=float, default=5.0)
    p.add_argument("--out", default="tmp/plate_20x20.stl")
    return p.parse_args(argv)


if __name__ == "__main__":
    a = _parse_argv()
    obj = build(a.width, a.depth, a.height)
    export_stl(a.out, obj)
