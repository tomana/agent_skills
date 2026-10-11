"""Shared helpers for headless Blender fixture modelling.

Import this at the top of every model script that runs inside Blender:

    import sys, pathlib
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    from _bootstrap import new_scene, box, cylinder, boolean, export_stl

Convention: **1 Blender unit == 1 millimetre.** BambuStudio reads STL as mm,
so modelling in mm means the exported part slices at real-world size.
"""
from __future__ import annotations

import pathlib
import bpy


def new_scene() -> None:
    """Start from a guaranteed-empty scene (no default cube/camera/light)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _finish(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    return obj


def box(size_xyz, location=(0.0, 0.0, 0.0), name="box"):
    """Axis-aligned box. `size_xyz` is (x, y, z) in mm."""
    sx, sy, sz = size_xyz
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = (sx, sy, sz)
    bpy.ops.object.transform_apply(scale=True)
    return _finish(obj)


def cylinder(diameter, height, location=(0.0, 0.0, 0.0), name="cyl", verts=64,
             rotation=(0.0, 0.0, 0.0)):
    """Z-aligned cylinder (before `rotation`, in radians, is applied).
    `diameter` and `height` in mm."""
    bpy.ops.mesh.primitive_cylinder_add(
        radius=diameter / 2.0, depth=height, location=location,
        vertices=verts, rotation=rotation,
    )
    obj = bpy.context.active_object
    obj.name = name
    return _finish(obj)


def cone(diameter, height, location=(0.0, 0.0, 0.0), name="cone", verts=48,
         rotation=(0.0, 0.0, 0.0)):
    """Cone with its base at `location` and the tip `height` further along +Z
    (before `rotation`, in radians, is applied about the base)."""
    bpy.ops.mesh.primitive_cone_add(
        radius1=diameter / 2.0, radius2=0.0, depth=height,
        location=location, vertices=verts, rotation=rotation,
    )
    obj = bpy.context.active_object
    obj.name = name
    # primitive_cone_add centres on the origin; shift the mesh so the base
    # (not the centre) sits at `location`, along the object's local +Z
    for v in obj.data.vertices:
        v.co.z += height / 2.0
    return _finish(obj)


def icosphere(radius, subdivisions=1, location=(0.0, 0.0, 0.0), name="ico"):
    """Icosphere. `subdivisions=1` is a plain 20-face icosahedron. Radius in mm."""
    bpy.ops.mesh.primitive_ico_sphere_add(
        radius=radius, subdivisions=subdivisions, location=location
    )
    obj = bpy.context.active_object
    obj.name = name
    return _finish(obj)


def wireframe(obj, thickness):
    """Replace faces with solid struts along every edge (printable wireframe).

    `thickness` in mm. Vertices are joined so struts meet cleanly at nodes.
    """
    mod = obj.modifiers.new(name="wire", type="WIREFRAME")
    mod.thickness = thickness
    mod.use_even_offset = True
    mod.use_replace = True
    mod.use_boundary = True
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    return _finish(obj)


def orient_face_down(obj, face_index=0):
    """Rotate `obj` so the given face's normal points straight down (-Z).

    Call this while the faces still exist (before `wireframe`).
    """
    import mathutils

    bpy.context.view_layer.update()
    poly = obj.data.polygons[face_index]
    n_world = (obj.matrix_world.to_3x3() @ poly.normal).normalized()
    q = n_world.rotation_difference(mathutils.Vector((0.0, 0.0, -1.0)))
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = q @ obj.rotation_quaternion
    bpy.context.view_layer.update()
    bpy.ops.object.transform_apply(rotation=True)
    return _finish(obj)


def drop_to_bed(obj):
    """Translate `obj` up/down so its lowest vertex sits on the bed (z == 0)."""
    bpy.context.view_layer.update()
    min_z = min((obj.matrix_world @ v.co).z for v in obj.data.vertices)
    obj.location.z -= min_z
    bpy.context.view_layer.update()
    bpy.ops.object.transform_apply(location=True)
    return _finish(obj)


def boolean(target, tool, operation="DIFFERENCE"):
    """Apply a boolean of `tool` onto `target` (target kept, tool deleted)."""
    mod = target.modifiers.new(name="bool", type="BOOLEAN")
    mod.operation = operation
    mod.object = tool
    mod.solver = "EXACT"
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(tool, do_unlink=True)
    return _finish(target)


def export_stl(filepath, obj=None) -> str:
    """Export the active (or given) object to a binary STL. Returns the path."""
    path = pathlib.Path(filepath).expanduser().resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    if obj is not None:
        _finish(obj)
    bpy.ops.wm.stl_export(filepath=str(path), export_selected_objects=bool(obj))
    print(f"STL_EXPORT_OK {path}")
    return str(path)
