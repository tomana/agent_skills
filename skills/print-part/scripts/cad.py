"""cad.py - small helpers for parametric FDM parts: trimesh + manifold3d booleans, shapely for 2D.

Import it from a uv inline script that sits next to it:

    #!/usr/bin/env -S uv run --script
    # /// script
    # requires-python = ">=3.11"
    # dependencies = ["trimesh","numpy","manifold3d","shapely","mapbox-earcut","networkx","scipy","rtree","lxml"]
    # ///
    from cad import *

Units are millimetres. Z is up and the print bed is z = 0.
"""
import math
from pathlib import Path
import numpy as np
import trimesh
from trimesh.creation import box as _box, cylinder as _cyl, extrude_polygon
from trimesh.transformations import translation_matrix as T, rotation_matrix as R

MF = dict(engine="manifold")          # every boolean goes through manifold3d: fast and watertight

# ---------------------------------------------------------------- fasteners
# Printed hole sizes (clearance included), socket head cap screws (ISO 4762). Rows marked "verified" printed and
# fitted well in PETG on a 0.4 mm nozzle; the rest are standard dimensions plus the same clearance, so print a
# coupon before trusting them on a big part.
HOLES = {
    #        clearance Ø, counterbore Ø x depth, hex nut trap across-flats x depth
    "M2.5": dict(clear=2.9, cb_d=5.0, cb_h=2.8, nut_af=5.3, nut_h=2.3, verified=True),
    "M3":   dict(clear=3.4, cb_d=6.0, cb_h=3.3, nut_af=5.8, nut_h=2.7, verified=True),
    "M4":   dict(clear=4.5, cb_d=7.6, cb_h=4.3, nut_af=7.3, nut_h=3.5, verified=True),
    "M5":   dict(clear=5.5, cb_d=9.2, cb_h=5.5, nut_af=8.4, nut_h=4.3, verified=False),
    "M6":   dict(clear=6.6, cb_d=11.2, cb_h=6.5, nut_af=10.4, nut_h=5.4, verified=False),   # clear 6.6 verified
}
STANDARD_LENGTHS = (6, 8, 10, 12, 16, 20, 25, 30, 35, 40, 45, 50)

def bolt_length(stack, engage_min, engage_max, lengths=STANDARD_LENGTHS, washer=0.0):
    """Pick screw lengths that fit a clamp stack.
    stack      = everything the screw passes through under its head (mm)
    engage_min = how far past the stack the tip must reach (through the nut / insert / slot lip + nut)
    engage_max = how far it may reach before it bottoms out (blind hole, T-slot depth)
    Returns [(length, tip_past_stack), ...] for every standard length inside the window."""
    return [(L, round(L - stack - washer, 2)) for L in lengths if engage_min - 1e-9 <= L - stack - washer <= engage_max + 1e-9]

# ---------------------------------------------------------------- primitives
def bx(x0, x1, y0, y1, z0, z1):
    """axis-aligned box from its extents (any order)"""
    x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1)); z0, z1 = sorted((z0, z1))
    return _box(extents=[x1 - x0, y1 - y0, z1 - z0], transform=T([(x0 + x1)/2, (y0 + y1)/2, (z0 + z1)/2]))

def zcyl(r, x, y, z0, z1, sections=48):
    """vertical cylinder (holes, bosses)"""
    c = _cyl(radius=r, height=abs(z1 - z0), sections=sections); c.apply_translation([x, y, (z0 + z1)/2]); return c

def cyl(r, center, axis, length, sections=48):
    """cylinder of `length` along axis 0/1/2, centred at `center`"""
    c = _cyl(radius=r, height=length, sections=sections)
    if axis == 0: c.apply_transform(R(math.pi/2, [0, 1, 0]))
    elif axis == 1: c.apply_transform(R(math.pi/2, [1, 0, 0]))
    c.apply_translation(center); return c

def hex_prism(across_flats, x, y, z0, z1):
    """hex nut trap: a 6-sided cylinder sized by the nut's across-flats (flat faces along x)"""
    c = _cyl(radius=across_flats/math.sqrt(3), height=abs(z1 - z0), sections=6)
    c.apply_translation([x, y, (z0 + z1)/2]); return c

def prism(pts, a0, a1, axis=0):
    """CONVEX polygon given in the plane perpendicular to `axis`, extruded from a0 to a1 along it.
    axis=0: pts are (y, z); axis=1: (x, z); axis=2: (x, y). Gussets, wedges, chamfered brackets."""
    n = len(pts); V = []
    for a in (a0, a1):
        for u, v in pts:
            V.append({0: [a, u, v], 1: [u, a, v], 2: [u, v, a]}[axis])
    F = []
    for i in range(1, n - 1): F += [[0, i + 1, i], [n, n + i, n + i + 1]]
    for i in range(n):
        j = (i + 1) % n; F += [[i, j, n + j], [i, n + j, n + i]]
    m = trimesh.Trimesh(np.array(V, float), np.array(F)); m.merge_vertices(); trimesh.repair.fix_normals(m); return m

def loft_sq(x, y, z0, z1, w0, w1, sections=4):
    """A frustum with a REGULAR POLYGON section, w0 across flats at z0 and w1 at z1.

    sections=4 is a square obelisk shaft or a pyramid; 3 is a tetrahedral cap; 8 an octagonal
    post. Set w1 tiny rather than 0 for a point - a zero-width top makes four coincident
    vertices and manifold3d will not call the result a volume."""
    import numpy as _np
    a = _np.linspace(0, 2*_np.pi, sections, endpoint=False) + _np.pi/sections
    r0, r1 = w0/2/math.cos(math.pi/sections), w1/2/math.cos(math.pi/sections)
    V = [[x + r0*math.cos(t), y + r0*math.sin(t), z0] for t in a]
    V += [[x + r1*math.cos(t), y + r1*math.sin(t), z1] for t in a]
    n = sections; F = []
    for i in range(n):
        j = (i+1) % n
        F += [[i, j, n+j], [i, n+j, n+i]]
    for i in range(1, n-1): F += [[0, i+1, i], [n, n+i, n+i+1]]
    m = trimesh.Trimesh(_np.array(V, float), _np.array(F)); m.merge_vertices()
    trimesh.repair.fix_normals(m); return m

def extrude(poly, h, z0=0.0):
    """shapely Polygon -> solid of height h from z0. Put HOLES in afterwards with diff() in 3D: holes baked into the
    2D polygon can crack the triangulation (a thin ring around a hole comes out broken)."""
    m = extrude_polygon(poly, h); m.apply_translation([0, 0, z0]); return m

# ---------------------------------------------------------------- booleans
def union(*ms): return trimesh.boolean.union(list(ms), **MF)
def diff(a, *ms): return trimesh.boolean.difference([a] + list(ms), **MF)
def inter(a, b): return trimesh.boolean.intersection([a, b], **MF)

def rot_z(m, deg, about=(0, 0, 0)):
    c = m.copy(); c.apply_transform(R(math.radians(deg), [0, 0, 1], about)); return c

def clean(m):
    m.merge_vertices(); trimesh.repair.fix_normals(m); return m

# ---------------------------------------------------------------- output
def to_bed(m):
    """copy moved so its bounding box starts at the origin (how it lies on the bed)"""
    p = m.copy(); p.apply_translation(-p.bounds[0]); return p

def export(m, name, out, world=False):
    """write <out>/<name>.stl, moved onto the bed - the file you slice.

    FLAT, in `out` itself: generated parts sit beside the script that makes
    them, so the folder tree is the assembly tree.

    `world=True` also writes <name>_world.stl in assembly coordinates. It is
    OPT-IN because it doubles the files in every part folder, and the thing
    that used to need it - the node assembly - now builds from the generators
    in memory instead, which cannot go stale.
    """
    d = Path(out); d.mkdir(parents=True, exist_ok=True)
    if world:
        m.export(str(d/f"{name}_world.stl"))
    p = to_bed(m); p.export(str(d/f"{name}.stl")); return p

# ---------------------------------------------------------------- checks (print them, every run)
def csink(center, direction, head_d=6.0, sections=48):
    """A 90 degree countersink: head_d wide at the surface, closing to a point
    head_d/2 in. `direction` points INTO the material.

    The mouth starts 0.5 mm OUTSIDE the face. A cutter ending exactly on a
    face leaves a skin across the hole.

    ROTATED HALF A SECTION, and that is not cosmetic. A countersink cone has
    to cross its own shank's radius somewhere, and zcyl() draws the shank as a
    48-gon. Draw the cone as a 48-gon IN THE SAME PHASE and the crossing
    circle lands on 48 pairs of vertices microns apart - fine in float64,
    merged into non-manifold vertices by the float32 of an STL. On a 2.5 mm
    plate with one M3 hole:

        hole 48-gon, cone 48  ->  disk euler 32, NOT watertight
        hole 48-gon, cone 96  ->  disk euler 32, NOT watertight   (2 x 48)
        hole 48-gon, cone 47  ->  clean
        hole 48-gon, cone 48 rotated half a step  ->  clean

    So it is phase, not resolution, and half a step is the fix that does not
    depend on picking a count coprime to someone else's."""
    h = head_d/2 + 0.5
    c = trimesh.creation.cone(radius=h, height=h, sections=sections)
    c = rot_z(c, 180.0/sections)
    d = np.asarray(direction, dtype=float); d = d/np.linalg.norm(d)
    c.apply_transform(trimesh.geometry.align_vectors([0, 0, 1], d))
    c.apply_translation(np.asarray(center, dtype=float) - 0.5*d)
    return c

def screw_hole(center, direction, head_d=6.0, shank_d=3.4, depth=6.0, sections=48):
    """A countersunk screw hole as ONE revolved solid: head cone and shank in
    a single surface, no boolean between them.

    `center` is on the face the head sinks into, `direction` points INTO the
    material. The mouth starts 0.5 mm outside the face - a cutter ending
    exactly on a face leaves a skin across the hole.

    USE THIS INSTEAD OF cyl() + csink(). Two overlapping cutters make the
    cone cross the shank's cylinder, and that crossing circle is a trap with
    two different faces depending on how the booleans are ordered:

      both cut in ONE diff        the cone never meets the shank in the
                                  result, but manifold3d corrupts the solid
                                  when the axis is not z. On a y-axis hole a
                                  DIFFERENCE made the part 982 mm3 BIGGER,
                                  and a later intersection claimed 1067 mm3
                                  of it lay inside a neighbour, at points
                                  where solid_at() says it has no material.
      shank first, cone second    the volume is right, but the crossing lands
                                  on 48 vertex pairs microns apart. float64
                                  keeps them, the float32 of an STL merges
                                  them, and the part is non-manifold on disk
                                  while reading watertight in memory. No
                                  section count escapes it: 47, 49, 96, 37
                                  and 23 against a 48-gon shank all failed,
                                  each with its own wrong disk euler.

    A revolve has no crossing to land badly. One cutter, one surface,
    watertight on every axis - and the disk mesh matches memory, which is the
    only test that counts.

    The 90 degree head means the radius falls 1:1 with depth, so the cone
    meets the shank at (head_d - shank_d)/2 in."""
    hr, sr = head_d / 2.0, shank_d / 2.0
    prof = np.array([[0.0, -0.5], [hr + 0.5, -0.5], [sr, hr - sr + 0.5],
                     [sr, depth], [0.0, depth]])
    c = trimesh.creation.revolve(prof, sections=sections)
    d = np.asarray(direction, dtype=float); d = d/np.linalg.norm(d)
    c.apply_transform(trimesh.geometry.align_vectors([0, 0, 1], d))
    c.apply_translation(np.asarray(center, dtype=float))
    return c

def assemble_up(start, extra=()):
    """Run the nearest ancestor assemble.py, so changing one part refreshes the
    node preview it belongs to.

    The folder tree is the assembly tree, so "the node above me" is just the
    first parent directory holding an assemble.py. Returns its exit code, or 0
    if this part is not under a node that has one."""
    import subprocess
    for d in [Path(start), *Path(start).parents]:
        a = d/"assemble.py"
        if a.is_file():
            print(f"\n  refreshing {d.name} assembly -> {a}")
            return subprocess.call([str(a), *extra])
    return 0

def bodies(m):
    return len(m.split(only_watertight=False))

def report(name, m, bed=180.0, margin=4.0):
    e = m.extents; fit = e[0] <= bed - 2*margin and e[1] <= bed - 2*margin
    print(f"  {name}: {e[0]:6.1f} x {e[1]:6.1f} x {e[2]:5.1f}  watertight {m.is_watertight}  bodies {bodies(m)}  "
          f"fits {bed:.0f} bed {fit}")
    return fit and m.is_watertight

def overlap(a, b):
    """intersection volume in mm3 (0 if the bounding boxes don't even touch)"""
    if not ((a.bounds[0] < b.bounds[1]).all() and (b.bounds[0] < a.bounds[1]).all()): return 0.0
    return inter(a, b).volume

def real_overlap(a, b, samples=5):
    """Intersection volume with the boolean's PHANTOM BODIES thrown out.

    overlap() alone cannot be trusted where two parts meet on a shared plane.
    A lap lying flat against a wall gives manifold3d a large coplanar face
    pair, and drilling a bolt hole puts a circle on it; the intersection then
    mis-resolves and reports a solid chunk of the NEIGHBOUR as overlap. On
    one assembly it read 543.36 mm3 between a plate's lip and the channel it
    rests on - and solid_at() says the plate has no material anywhere in
    it. Moving the plate 0.01 mm off the shared plane drops the same
    measurement to 0.20 mm3; moving it 0.05 mm INTO the channel gives
    18.77 mm3, which is the honest rate for 375 mm2 of contact. So the real
    overlap at zero offset is zero.

    That number got a working joint deleted from this design once. The test
    that catches it is point membership: a phantom body is not inside both
    meshes, so sample each body and keep only the ones that are.

    Slivers thinner than the sampling can still slip through, which is what
    the caller's contact-noise tolerance is for - this removes the big lies,
    not the small ones.

    Boxes that do not even TOUCH cannot share a body, phantom or real, so
    they skip the boolean - most pairs in an assembly's clash check are like
    that. Touching boxes still go through: a shared plane is exactly where
    the phantoms come from."""
    if ((a.bounds[1] < b.bounds[0]) | (b.bounds[1] < a.bounds[0])).any():
        return 0.0
    it = inter(a, b)
    if it.volume == 0.0:
        return 0.0
    total = 0.0
    for body in it.split(only_watertight=False):
        if abs(body.volume) < 1e-9:
            continue
        # INTERIOR points. body.sample() samples the SURFACE, and a phantom
        # body's surface lies on the real part's own faces, so every sample
        # read as inside and the phantom survived the filter. volume_mesh()
        # rejection-samples the inside, which is the question being asked.
        pts = [body.centroid, (body.bounds[0] + body.bounds[1]) / 2.0]
        try:
            pts += list(trimesh.sample.volume_mesh(body, samples))
        except Exception:
            pass
        ina, inb = solid_at(a, pts), solid_at(b, pts)
        hits = sum(1 for x, y in zip(ina, inb) if x and y)
        if hits * 2 > len(pts):          # majority, not any
            total += abs(body.volume)
    return total

def worst_overlap(parts, neighbours):
    return max((overlap(p, q) for p in parts for q in neighbours), default=0.0)

def section(m, origin, normal, drop):
    """planar section of m as ONE shapely (Multi)Polygon in the 2 axes left after dropping axis `drop`.
    Loops are combined with symmetric difference, so holes come out as holes. Needs scipy."""
    from shapely.geometry import Polygon
    s = m.section(plane_origin=origin, plane_normal=normal); acc = Polygon()
    if s is None: return acc
    keep = [i for i in range(3) if i != drop]
    for lp in s.discrete:
        if len(lp) >= 4: acc = acc.symmetric_difference(Polygon(lp[:, keep]).buffer(0))
    return acc

def solid_at(m, pts):
    """True where each point is inside m. Use it to probe that a bolt axis is open through every part it
    passes, and that the material a few mm off the axis is solid. Needs rtree."""
    return list(m.contains(np.asarray(pts, float)))
