"""Project an SVG onto a part - find the flat area, fit the art, cut it in.

    import svgmark
    plate = svgmark.engrave(plate, "logo.svg", z=FLOOR, depth=0.6,
                            align="right", margin=3.0)

ONE CALL. It measures where there is room, scales the artwork to fill it,
cuts it, and prints what it did. The three things that went wrong doing this
by hand are each handled here rather than left to the caller:

1. THE CLEAR AREA IS MEASURED, NOT DERIVED. Working out "the floor, less the
   wall, less where the strip sits" arithmetically got it wrong twice in one
   afternoon - once 16 mm wide when it was really 57, once with a part's
   WIDTH used where its LENGTH was meant, which put the mark under the very
   thing it was supposed to avoid. `region()` takes a section of the solid
   just below the face and subtracts a section just above it. What is left
   is flat face with nothing standing on it. It cannot disagree with the
   part, because it IS the part.

2. STROKE WIDTHS ARE A MILLIMETRE PROBLEM. Artwork drawn for a screen is
   mostly centrelines, and their widths are in page units. 0.33 units in an
   800 unit viewBox is 0.02 mm on a 45 mm mark: invisible, unprintable, and
   dropped by the slicer without a word. `min_stroke` is the floor, applied
   in the drawing's own units once the scale is known, so the thinnest line
   lands at exactly that and heavier ones keep their weight.

3. LIGHT PAINT IS A HOLE. Two-colour artwork uses white to cut back into
   black - an outlined shape is `fill="#ffffff" stroke="#121212"`. Treat
   "has a fill" as "is material" and it comes out a solid slab. svgpoly
   paints in document order and subtracts the light.

WHAT IT DOES NOT DO: curved surfaces. This projects straight down a single
axis onto a flat face. A mark on the side of a drafted wall wants a
different tool.
"""
import pathlib

import cad
import svgpoly


def region(mesh, z, clear=2.0, axis=2):
    """The flat face at `z` with nothing standing on it, as a 2D polygon.

    A section of the solid just below the face, less a section `clear` above
    it. Exact and fast - no sampling grid, and no chance of disagreeing with
    the mesh."""
    import numpy as np
    n = np.eye(3)[axis]
    below = cad.section(mesh, n * (z - 0.2), n, axis)
    above = cad.section(mesh, n * (z + clear), n, axis)
    if below is None or below.is_empty:
        raise ValueError(f"nothing solid just under z={z}")
    return below if above is None or above.is_empty else below.difference(above)


def fit(art, poly, align="center", margin=2.0, width=None):
    """Scale `art` to fill `poly` inset by `margin`, and place it.

    `align` is where it goes when one axis runs out first: center, left,
    right, near (-y) or far (+y), or a PAIR for a corner - ("left", "far").
    The binding axis is worked out rather than assumed; artwork is rarely the
    same shape as the space.

    `width` overrides the fill and scales to that width instead, for when
    several marks on different parts should look like a set rather than each
    filling whatever its own part happens to allow."""
    import shapely.affinity as aff
    x0, y0, x1, y1 = poly.buffer(-margin).bounds
    ax0, ay0, ax1, ay1 = art.bounds
    k = (width / (ax1 - ax0) if width else
         min((x1 - x0) / (ax1 - ax0), (y1 - y0) / (ay1 - ay0)))
    art = aff.scale(art, k, k, origin="center")
    ax0, ay0, ax1, ay1 = art.bounds
    ax, ay = align if isinstance(align, (tuple, list)) else (align, align)
    dx = {"left": x0 - ax0, "right": x1 - ax1}.get(
        ax, (x0 + x1) / 2 - (ax0 + ax1) / 2)
    dy = {"near": y0 - ay0, "far": y1 - ay1}.get(
        ay, (y0 + y1) / 2 - (ay0 + ay1) / 2)
    return aff.translate(art, dx, dy)


def cutter(art, z, depth):
    """`art` as a solid to subtract: one prism per island, concatenated.

    Not unioned - the islands do not touch, and a 31-way boolean is work for
    no result. It stands 1 mm proud of the face so the cut cannot leave a
    film on it."""
    import trimesh
    gs = list(getattr(art, "geoms", [art]))
    return trimesh.util.concatenate(
        [cad.extrude(g, depth + 1.0, z - depth) for g in gs if g.area > 0.01])


def plan(mesh, svg, z, min_stroke=0.6, align="center", margin=2.0,
         clear=2.0, into=None, width=None):
    """Measure and fit, WITHOUT cutting: returns (art, region).

    Split out from engrave() so a preview and the part cannot disagree. They
    did, the first time: the preview sized each mark from the region's height
    and the part sized it from the fit, and the preview was reporting marks
    half again too big. Anything that wants to know what a mark will look
    like asks this, and gets exactly what the cutter gets."""
    from shapely.geometry import box as sbox
    poly = region(mesh, z, clear=clear)
    if into is not None:
        poly = poly.intersection(sbox(into[0], into[2], into[1], into[3]))
    if poly.is_empty:
        raise ValueError("no clear face to put the mark on")
    poly = max(getattr(poly, "geoms", [poly]), key=lambda g: g.area)
    art = svgpoly.load(svg, height=poly.bounds[3] - poly.bounds[1],
                       min_stroke=min_stroke)
    return fit(art, poly, align=align, margin=margin, width=width), poly


def engrave(mesh, svg, z, depth=0.6, min_stroke=0.6, align="center",
            margin=2.0, clear=2.0, name=None, into=None, width=None):
    """Measure, fit, cut, report. Returns (mesh, (width, height) of the mark).

    `into` restricts the search to a sub-rectangle (x0, x1, y0, y1) of the
    face - for when the face is big and the mark belongs at one end of it."""
    art, poly = plan(mesh, svg, z, min_stroke=min_stroke, align=align,
                     margin=margin, clear=clear, into=into, width=width)
    out = cad.diff(mesh, cutter(art, z, depth))
    _report(name or pathlib.Path(svg).stem, poly, art, depth, min_stroke,
            mesh, out)
    a = art.bounds
    return out, (a[2] - a[0], a[3] - a[1])


def _report(name, poly, art, depth, min_stroke, before, after):
    px0, py0, px1, py1 = poly.bounds
    ax0, ay0, ax1, ay1 = art.bounds
    gs = list(getattr(art, "geoms", [art]))
    print(f"    {name}: {ax1 - ax0:.1f} x {ay1 - ay0:.1f} mm, "
          f"{len(gs)} islands, {depth:g} deep, min stroke {min_stroke:g}")
    print(f"      the clear face measured {px1 - px0:.1f} x {py1 - py0:.1f} "
          f"at x {px0:.1f}..{px1:.1f}, y {py0:.1f}..{py1:.1f}")
    print(f"      the mark sits at x {ax0:.1f}..{ax1:.1f}, "
          f"y {ay0:.1f}..{ay1:.1f}  -> margins "
          f"{ax0 - px0:.1f} / {px1 - ax1:.1f} / {ay0 - py0:.1f} / "
          f"{py1 - ay1:.1f}")
    print(f"      took {(before.volume - after.volume) / 1000:.2f} cm3 out")


def place_on_plane(art, centre, normal, up, depth, over=1.0):
    """`art` (2D, centred on the origin) as a solid lying on a plane in space.

    The prism runs from `depth` BEHIND the plane to `over` in front of it, so
    subtracting it cuts a recess exactly `depth` deep into whatever the plane
    is the surface of - and the `over` keeps the cutter from stopping on the
    face, which leaves a film.

    `normal` points OUT of the material, `up` is which way the artwork's +y
    goes along the face. They must be perpendicular; for a sloped face both
    come from the same slope, so they are.

    This is the piece svgmark did not have. engrave() projects straight down
    onto a horizontal face, which is right for a plate's bed and useless on
    the side of a tapered obelisk."""
    import numpy as np
    import trimesh

    n = np.asarray(normal, float); n /= np.linalg.norm(n)
    u = np.asarray(up, float)
    u = u - n * (u @ n)                       # force perpendicular
    u /= np.linalg.norm(u)
    r = np.cross(u, n)                        # right-handed (r, u, n)

    gs = list(getattr(art, "geoms", [art]))
    solid = trimesh.util.concatenate(
        [cad.extrude(g, depth + over, -depth) for g in gs if g.area > 0.01])
    T = np.eye(4)
    T[:3, 0], T[:3, 1], T[:3, 2] = r, u, n
    T[:3, 3] = np.asarray(centre, float)
    solid.apply_transform(T)
    return solid


def engrave_plane(mesh, svg, centre, normal, up, height, depth=0.5,
                  min_stroke=0.5, name=None, report=False):
    """Cut `svg` into a flat face of `mesh`, scaled to `height` mm."""
    art = svgpoly.load(svg, height=height, min_stroke=min_stroke)
    out = cad.diff(mesh, place_on_plane(art, centre, normal, up, depth))
    if report:
        b = art.bounds
        print(f"      {name or pathlib.Path(svg).stem:28s} "
              f"{b[2]-b[0]:5.2f} x {b[3]-b[1]:5.2f} mm, {depth:g} deep, "
              f"{(mesh.volume - out.volume):6.1f} mm3")
    return out
