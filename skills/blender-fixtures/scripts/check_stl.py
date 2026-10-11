"""Sanity-check an exported STL before wasting a slice on it: report its
bounding box and non-manifold edge count, and optionally render a preview.

Non-manifold edges are what make BambuStudio bail out with return_code -100,
so this catches the usual boolean mistakes (coplanar tool/target faces) in a
couple of seconds instead of after a failed slice.

Run headless:
    /Applications/Blender.app/Contents/MacOS/Blender --background \
        --python skills/blender-fixtures/scripts/check_stl.py \
        -- tmp/part.stl --png tmp/part.png
"""
from __future__ import annotations

import argparse
import math
import pathlib
import sys

import bmesh
import bpy
import mathutils


def _parse_argv():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("stl")
    p.add_argument("--png", help="also render an isometric preview here")
    p.add_argument("--res", type=int, default=900)
    return p.parse_args(argv)


def _clear():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)


def _stats(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bad = sum(1 for e in bm.edges if not e.is_manifold)
    bm.free()
    vs = [obj.matrix_world @ v.co for v in obj.data.vertices]
    dims = tuple(max(getattr(v, a) for v in vs) - min(getattr(v, a) for v in vs)
                 for a in "xyz")
    return bad, dims, [(min(getattr(v, a) for v in vs),
                        max(getattr(v, a) for v in vs)) for a in "xyz"]


def _render(objs, path, res):
    """Ortho three-quarter view framed on everything in the scene."""
    xs = [(o.matrix_world @ v.co) for o in objs for v in o.data.vertices]
    lo = [min(getattr(v, a) for v in xs) for a in "xyz"]
    hi = [max(getattr(v, a) for v in xs) for a in "xyz"]
    # bounding-box centre, NOT the vertex mean - a mean is pulled towards
    # whichever end of the part happens to be more finely tessellated
    ctr = [(l + h) / 2.0 for l, h in zip(lo, hi)]
    span = max(h - l for l, h in zip(lo, hi))

    bpy.ops.object.camera_add()
    cam = bpy.context.active_object
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = span * 1.9
    cam.rotation_euler = (math.radians(58.0), 0.0, math.radians(45.0))
    # place the camera by rotating its own +Z (the direction it looks *from*),
    # so the view stays centred whatever the angle
    back = mathutils.Vector((0.0, 0.0, 1.0))
    back.rotate(mathutils.Euler(cam.rotation_euler, "XYZ"))
    d = span * 3.0
    cam.location = mathutils.Vector(ctr) + back * d
    # an ortho camera still clips, and the default clip_end of 1000 is closer
    # than this for any part over ~200 mm - which silently renders an empty
    # frame rather than failing
    cam.data.clip_start = max(0.01, d * 0.01)
    cam.data.clip_end = d * 4.0
    bpy.context.scene.camera = cam

    bpy.ops.object.light_add(type="SUN", location=(ctr[0], ctr[1], ctr[2] + d))
    bpy.context.active_object.data.energy = 4.0

    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.show_cavity = True
    sc.render.resolution_x = sc.render.resolution_y = res
    sc.render.filepath = str(pathlib.Path(path).resolve())
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    a = _parse_argv()
    _clear()
    bpy.ops.wm.stl_import(filepath=str(pathlib.Path(a.stl).resolve()))
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    total_bad = 0
    for o in objs:
        bad, dims, ext = _stats(o)
        total_bad += bad
        print(f"MESH {o.name}: {dims[0]:.1f} x {dims[1]:.1f} x {dims[2]:.1f} mm"
              f"  z=[{ext[2][0]:.2f}, {ext[2][1]:.2f}]"
              f"  non-manifold edges: {bad}")
    if a.png:
        _render(objs, a.png, a.res)
        print(f"PNG_OK {pathlib.Path(a.png).resolve()}")
    print("CHECK_OK" if total_bad == 0 else f"CHECK_BAD {total_bad}")
