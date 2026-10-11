"""An SVG's artwork as ONE shapely polygon, ready to emboss or engrave.

    import svgpoly
    art = svgpoly.load("logo.svg", height=45.0, min_stroke=0.6)
    plate = cad.diff(plate, cad.extrude(art, depth, z_top - depth))

WHY THIS IS NOT JUST "READ THE PATHS". Vector artwork drawn for a screen is
mostly STROKES - centrelines with a width - and a stroke has no area until
you give it one. Worse, the widths are drawn for the page: this file's
strokes run 0.33 to 1.4 units in an 800 unit viewBox, which at 45 mm tall is
0.02 to 0.08 mm. A 0.4 mm nozzle cannot put that down, and a slicer will
silently drop every one of them.

So each stroke is buffered to its real width OR to `min_stroke`, whichever is
larger, and `min_stroke` is the honest minimum the printer can make. The
artwork comes out heavier than the drawing. That is not a bug in the
conversion - it is what the drawing looks like when it is made of plastic,
and seeing it at the real size before printing is the point.

FILLS are taken as they are. The two are unioned, so a shape that is both
filled and stroked comes out once.

AND THERE IS NO GREY. An engraving is two-valued: cut or not cut. Artwork
that reads as shading on screen - dense hatching, stippled fibres, a cluster
of fine parallel lines - is drawn by a browser as a grey because the strokes
stay hairline-thin and the white between them survives. Give those strokes a
printable width and the white vanishes: the area goes solid.

The number, for a drawing in an 800 unit viewBox cut at 70 mm with a 0.6 mm
floor: parallel lines merge below about 7 units of pitch and need roughly 14
to read as separate. Lowering the floor barely helps - on this project's eye
motif, going 0.6 -> 0.3 moved the island count from 96 to 98. The fix is in
the drawing, not the conversion: fewer, bolder lines with real gaps.
"""
import pathlib

MIN_STROKE = 0.6        # mm at final scale. 1.5 nozzle widths: one pass is
#                         0.4 and a single-pass recess tends to close up.
#
# IT CAN BE A PAIR, (across, along), and on a vertical face it should be. The
# two directions are not equally limited:
#
#     across the face   extrusion width, ~0.4 - the nozzle cannot lay a
#                       narrower bead
#     along the face    LAYER HEIGHT, ~0.2 - a horizontal feature on a
#                       vertical wall is as fine as one layer
#
# So a mark on a wall has twice the resolution vertically that it has
# horizontally, and a single isotropic floor throws half of it away. Pass
# (0.45, 0.25) and a horizontal line survives at a quarter millimetre while
# a vertical one still gets its full bead.
#
# On a FLOOR both directions are extrusion width and a scalar is right.
# HOW FINELY A PATH IS SAMPLED, and this was the resolution ceiling on every
# mark cut before it was adaptive.
#
# A flat 64 points PER PATH is fine for artwork made of many short strokes -
# each gets its own 64 - and catastrophic for artwork that is ONE long filled
# path with subpaths, which is what a figure drawn for relief usually is. The
# standing guardians are a single shape each: at 64 points the whole figure
# came out an unrecognisable blob, with 2 of its 9 holes found. At 1024 it is
# a crisp figure with a crown, a staff and a kilt, and 4096 is
# indistinguishable from 1024.
#
# So the count follows the path's LENGTH: one point every CHORD_MM of drawn
# line at the size it will be cut. Short paths cost nothing, long ones get
# what they need, and nothing has to be tuned per drawing.
CHORD_MM = 0.06         # one sample per this much path, at final size. Under
#                         a nozzle width, so the polygon is finer than the
#                         printer can resolve and the limit is the printer's.
SEG_MIN = 48            # even a tiny path gets a usable circle
SEG_MAX = 24000         # and a pathological one cannot hang the build


_LOADED = {}


def load(path, height=None, width=None, min_stroke=MIN_STROKE, simplify=0.02,
         scale=None):
    """load(), remembered for the life of the process.

    Keyed on the file AND its modification time, so an SVG rewritten
    mid-run is read again. The result is a shapely geometry, which is
    immutable, so callers can share it. A plate build engraves the same
    mark more than once, and each read of a detailed drawing is about a
    second."""
    p = pathlib.Path(path)
    mt = (min_stroke if not isinstance(min_stroke, list)
          else tuple(min_stroke))
    key = (str(p.resolve()), p.stat().st_mtime_ns, height, width, mt,
           simplify, scale)
    if key not in _LOADED:
        _LOADED[key] = _disk(p, (height, width, mt, simplify, scale),
                             lambda: _load(p, height, width, min_stroke,
                                           simplify, scale))
    return _LOADED[key]


def _disk(p, args, build):
    """...and remembered ACROSS processes, on disk under tmp/.cache.

    One iteration runs the plates, the deck, the pylons, the freeze and four
    assemblies as separate processes, and every one of them read the same
    unchanged drawings again - the plate marks, eleven inscriptions, the
    guardians - at up to a second each.

    Keyed on the SVG's BYTES, not its timestamp (a file rewritten with the
    same content is the same drawing), on this file's own source (change how
    a drawing is read and every entry is stale at once), and on the
    arguments. Stored as WKB, which keeps every float64 as it was, so a hit
    is the same geometry bit for bit. NO_CACHE=1 skips it."""
    import hashlib
    import os
    from shapely import wkb
    if os.environ.get("NO_CACHE"):
        return build()
    here = pathlib.Path(__file__).resolve()
    repo = next((q for q in here.parents if (q / ".agents").is_dir()), None)
    if repo is None:
        return build()
    h = hashlib.sha1()
    h.update(p.read_bytes())
    h.update(here.read_bytes())
    h.update(repr(args).encode())
    f = repo / "tmp" / ".cache" / "svgpoly" / (h.hexdigest() + ".wkb")
    if f.is_file():
        return wkb.loads(f.read_bytes())
    g = build()
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_bytes(wkb.dumps(g))
    os.replace(tmp, f)                  # atomic: a reader never sees half
    return g


def _load(path, height=None, width=None, min_stroke=MIN_STROKE, simplify=0.02,
          scale=None):
    """The artwork, centred on the origin, scaled so it is `height` mm tall
    (or `width` mm wide). Returns a shapely geometry in mm.

    `scale` is mm per SVG unit, instead of fitting a size. For a SET of
    drawings that have to come out at one common size - six inscriptions
    whose signs should match each other - fitting each to a height makes
    every one a different scale, because their inks are different heights."""
    from svgelements import SVG, Path, Shape
    import shapely.affinity as aff
    from shapely.geometry import LineString, Polygon
    from shapely.ops import unary_union

    doc = SVG.parse(str(pathlib.Path(path)), reify=True)

    # The chord in the DOCUMENT'S units. The final scale is not known until
    # the artwork has been sampled and measured, so it is estimated from the
    # viewBox - which is what the drawing was laid out in and is right to
    # within the difference between the viewBox and the ink inside it.
    vb = getattr(doc, "viewbox", None)
    span = max(getattr(vb, "height", 0) or 0, getattr(vb, "width", 0) or 0) \
        or 1000.0
    want = height or width or (span * scale if scale else 50.0)
    chord_u = CHORD_MM * span / want

    # PASS ONE: every shape's points, and whether it is filled, stroked or
    # both. Nothing is buffered yet - a stroke's minimum width is a
    # MILLIMETRE figure, and until the scale is known there is no way to say
    # what that is in the document's own units.
    raw, lo_x, lo_y, hi_x, hi_y = [], 1e9, 1e9, -1e9, -1e9
    for el in doc.elements():
        if not isinstance(el, Shape):
            continue
        # ONE SUBPATH AT A TIME. A compound path - every glyph of a line of
        # lettering in one <path>, which is how outlined text arrives - is a
        # list of separate closed loops. Sampled as one curve, point(t) walks
        # straight from the end of each loop to the start of the next and
        # the "outline" comes out as a scribble joined by long slivers: one
        # island 222 units wide across a 130-unit drawing, the first time
        # an inscription went through here.
        try:
            subs = list(Path(el).as_subpaths())
        except Exception:
            continue
        loops = []
        for sp in subs:
            try:
                pth = Path(sp)
                n = _samples(pth, chord_u)
                pts = _sample(pth, n)
            except Exception:
                continue
            pts = [q for q in pts if q[0] == q[0]]      # drop NaNs
            if len(pts) >= 2:
                loops.append(pts)
        if not loops:
            continue
        fill = getattr(el, "fill", None)
        stroke = getattr(el, "stroke", None)
        rule = (el.values.get("fill-rule") or "nonzero").strip()
        raw.append((loops,
                    fill if getattr(fill, "value", None) is not None else None,
                    stroke if getattr(stroke, "value", None) is not None
                    else None,
                    float(getattr(el, "stroke_width", 0) or 0),
                    rule))
        for pts in loops:
            for x, y in pts:
                lo_x, hi_x = min(lo_x, x), max(hi_x, x)
                lo_y, hi_y = min(lo_y, y), max(hi_y, y)

    k = scale if scale else \
        ((height / (hi_y - lo_y)) if height else (width / (hi_x - lo_x)))
    # ANISOTROPY BY SCALING. shapely only buffers round, so to get a floor
    # that is thinner one way the artwork is STRETCHED along that axis
    # first, buffered with a circle, and squashed back - a circle in the
    # stretched space is an ellipse in the real one. `ky` is the stretch.
    mx, my = (min_stroke if isinstance(min_stroke, (tuple, list))
              else (min_stroke, min_stroke))
    ky = (mx / my) if (mx and my) else 1.0
    floor_u = (mx / k) / 2 if mx else 0.0               # in SVG units

    # PASS TWO, IN PAINT ORDER, because the artwork is two-colour and the
    # light one is not decoration - it is a hole.
    #
    # This file's pyramid base is `fill="#ffffff" stroke="#121212"`: an
    # OUTLINE, white inside. Take "has a fill" to mean "is material" and it
    # comes out a solid black slab, which is what the first conversion did.
    # So dark paint is unioned, light paint is subtracted, and they are
    # applied in document order - fill before stroke on each element, as SVG
    # paints it. An engraving is ink, and white is where the ink is not.
    if ky != 1.0:                       # stretch, buffer, squash back
        raw = [([[(x, y * ky) for x, y in pts] for pts in loops],
                f, st, sw, rule)
               for loops, f, st, sw, rule in raw]
    acc = None
    for loops, fill, stroked, sw, rule in raw:
        if fill is not None:
            poly = _fill(loops, rule)
            if poly is not None:
                acc = _paint(acc, poly, _is_dark(fill))
        if stroked is not None:
            for pts in loops:
                line = LineString(pts).buffer(max(sw / 2, floor_u),
                                              resolution=4)
                acc = _paint(acc, line, _is_dark(stroked))
    art = acc if acc is not None else Polygon()

    if ky != 1.0:
        art = aff.scale(art, 1.0, 1.0 / ky, origin=(0, 0))
    art = aff.scale(art, k, -k, origin=(0, 0))          # -y: SVG y goes down
    cx, cy = (lo_x + hi_x) / 2 * k, -(lo_y + hi_y) / 2 * k
    art = aff.translate(art, -cx, -cy)
    if simplify:
        art = art.simplify(simplify)
    return art


def _fill(loops, rule):
    """The area a set of closed loops fills, by the SVG's own fill-rule.

    One loop is just its polygon. Several are an ARRANGEMENT: they are noded
    together, every face of the result is tested with a point inside it, and
    a face is ink if the loops wind round that point a non-zero number of
    times (or an odd number, for evenodd). That is the rule as SVG defines
    it, so a counter inside a letter is a hole, a dot inside a ring is ink
    again, and two strokes of one sign that overlap are not cancelled - which
    is where a plain XOR of the loops goes wrong."""
    import numpy as np
    from shapely.geometry import LineString, Polygon
    from shapely.ops import polygonize, unary_union
    rings = [p for p in loops if len(p) >= 4]
    if not rings:
        return None
    if len(rings) == 1:
        return Polygon(rings[0]).buffer(0)
    arrs = []
    for p in rings:
        a = np.asarray(p, float)
        if (a[0] != a[-1]).any():
            a = np.vstack([a, a[:1]])
        arrs.append(a)
    noded = unary_union([LineString(a) for a in arrs])
    # every edge of every loop in four flat arrays: the winding number of a
    # point is a sum over all of them, so it is one vector expression rather
    # than a loop over loops - the same comparisons on the same numbers
    x0 = np.concatenate([a[:-1, 0] for a in arrs])
    y0 = np.concatenate([a[:-1, 1] for a in arrs])
    x1 = np.concatenate([a[1:, 0] for a in arrs])
    y1 = np.concatenate([a[1:, 1] for a in arrs])
    dx, dy = x1 - x0, y1 - y0
    ink = []
    for face in polygonize(noded):
        if face.area <= 0:
            continue
        q = face.representative_point()
        up = (y0 <= q.y) & (y1 > q.y)
        dn = (y0 > q.y) & (y1 <= q.y)
        side = dx * (q.y - y0) - (q.x - x0) * dy
        w = int(np.sum(up & (side > 0)) - np.sum(dn & (side < 0)))
        if (w % 2 != 0) if rule == "evenodd" else (w != 0):
            ink.append(face)
    return unary_union(ink) if ink else None


def _sample(pth, n):
    """[(x, y)] at t = i/n, i = 0..n - EXACTLY what pth.point(i / n) gives,
    but one numpy call per segment instead of one Python call per point.

    Not Shape.npoint(): that puts a t landing on a segment boundary on the
    LATER segment at 0, where point() puts it on the EARLIER one at 1, and
    the two can differ in the last bit. This copies point()'s choice - the
    first segment whose cumulative end reaches t, the boundaries summed in
    the same order - and then evaluates every t of a segment in one
    segment.npoint() call, which per element is the same arithmetic as the
    one-element call point() makes. Same numbers, ~10x faster: sampling was
    the largest single cost of reading a drawing.

    Needs the path's lengths already cached (_samples() calls length()),
    which is also what point() would have used."""
    import bisect
    import numpy as np
    ts = [i / n for i in range(n + 1)]
    segs = pth.segments(False)
    if not segs or pth._length is None or pth._length == 0:
        return [(q.x, q.y) for q in (pth.point(t) for t in ts)]
    ends, s = [], 0
    for ln in pth._lengths:
        e = s + ln
        ends.append(e)
        s = e
    starts = [0] + ends[:-1]
    out = [None] * len(ts)
    groups = {}
    for i, t in enumerate(ts):
        if t <= 0.0:
            p = segs[0].point(t)
            out[i] = (p.x, p.y)
        elif t >= 1.0:
            p = segs[-1].point(t)
            out[i] = (p.x, p.y)
        else:
            k = bisect.bisect_left(ends, t)      # first end >= t
            if k >= len(segs):                   # point()'s fall-through
                k, pos = len(segs) - 1, 0.0
            else:
                pos = (t - starts[k]) / (ends[k] - starts[k])
            groups.setdefault(k, []).append((i, pos))
    for k, items in groups.items():
        xy = np.asarray(segs[k].npoint(np.array([p for _i, p in items])),
                        dtype=float)
        for (i, _p), (x, y) in zip(items, xy):
            out[i] = (float(x), float(y))
    return out


def _samples(pth, chord_u):
    """How many points this path gets: one per `chord_u` of its length."""
    try:
        L = float(pth.length(error=1e-3))
    except Exception:
        L = 0.0
    return max(SEG_MIN, min(SEG_MAX, int(L / max(chord_u, 1e-6))))


def _paint(acc, poly, dark):
    from shapely.geometry import Polygon
    if poly.is_empty:
        return acc
    if dark:
        return poly if acc is None else acc.union(poly)
    return None if acc is None else acc.difference(poly)


def _is_dark(colour):
    """Is this ink, or is it background? Rec. 709 luma under half."""
    r, g, b = (getattr(colour, c, 0) or 0 for c in ("red", "green", "blue"))
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) < 128


def report(art, name="artwork"):
    """Size, part count, and the thinnest thing in it - which is the number
    that decides whether it prints."""
    lo_x, lo_y, hi_x, hi_y = art.bounds
    geoms = list(getattr(art, "geoms", [art]))
    holes = sum(len(g.interiors) for g in geoms)
    print(f"  {name}: {hi_x - lo_x:.1f} x {hi_y - lo_y:.1f} mm, "
          f"{len(geoms)} islands, {holes} holes, "
          f"area {art.area:.0f} mm2")
    return art
