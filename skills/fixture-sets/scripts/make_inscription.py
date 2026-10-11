#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["fonttools", "matplotlib", "shapely", "numpy",
#                 "svgelements"]
# ///
"""Write hieroglyph inscription SVGs in one consistent house style.

    make_inscription.py --out DIR                       # every entry below
    make_inscription.py --out DIR --stem the_name \
        --signs "D004 N035 A001 _ D028 X001 A009" \
        --reading "jr.n.j kꜣt" --meaning "I have done the work"

THE HOUSE STYLE (measure your own set's and change the constants to match):

    canvas      130, 150 or 210 wide by 42, in mm, viewBox in the same units
    the signs   one row, about 16 units tall, centred, y ~6..23, at most
                5 units from either side
    the Latin   the file name, EXACTLY, underscores and ".svg" and all, in
                DejaVu Serif Bold, about 7.5 units tall at y ~27..35, at most
                15 from either side, centred on its own
    paths       one compound <path> per group, pure black, nonzero, no live
                transforms, no fonts, no strokes - every coordinate baked

The groups are id="hieroglyphs" and id="latin-text", so a consumer can take
the signs and the caption apart - e.g. to set the signs upright in a column
with the caption running alongside.

SIGNS ARE GIVEN BY GARDINER NUMBER and looked up through Unicode's names -
"D021" is EGYPTIAN HIEROGLYPH D021 - so a reading can be checked against a
sign list and a codepoint cannot be mistyped.

QUADRATS, IN MANUEL DE CODAGE: a space separates quadrats, ":" stacks signs
inside one, "_" is a word break. Egyptian is not written as a string of
signs on a line - small flat signs (water, bread, mouth) are stacked into a
square with their neighbours - and setting them one after another on a
baseline is what a font does and what none of the drawings here do.

THICKENED. Noto draws its signs as hairline line-art; the drawings in the
folder are bold, and the one of them made from Noto says it was thickened.
So every sign's outline is pushed out SIGN_BOLD after it is placed.

Readings are PROVISIONAL MODERN EGYPTIAN unless you know better: built from
attested words, not quotations of anything ancient - and each file's <desc>
says so, so nobody mistakes it for a source.
"""
import pathlib
import unicodedata

HERE = pathlib.Path(__file__).resolve().parent
OUT = pathlib.Path.cwd() / "inscriptions"     # --out overrides
SIGNS = ("/System/Library/Fonts/Supplemental/"
         "NotoSansEgyptianHieroglyphs-Regular.ttf")

SIGN_H = 16.0           # the sign row's em, in canvas units
SIGN_TOP = 6.5          # its top edge
SIGN_SIDE = 5.0
SIGN_BOLD = 0.22        # outward, canvas units - Noto's line to the folder's
SIGN_GAP = 0.12         # between quadrats, in ems
STACK_GAP = 0.06        # between signs stacked in a quadrat, in ems
LATIN_H = 7.5           # the caption's height, ascender to descender
LATIN_MID = 31.0        # its centre line
LATIN_SIDE = 15.0
WORD = 0.35             # a word break, in sign ems
CANVASES = (130.0, 150.0, 210.0)

INSCRIPTIONS = {
    # "I have done the work": jr.n.j, the eye of "do" with the past n and
    # the seated man of "I"; kꜣt "work", with the man carrying a basket.
    "the_work_is_done": dict(
        signs="D004 N035 A001 _ D028:X001 A009",
        reading="jr.n.j kꜣt",
        meaning="I have done the work"),
    # "everything is good": nfr, the heart and windpipe; nb "all".
    "everything_is_good": dict(
        signs="F035 _ V030",
        reading="nfr nb",
        meaning="All is good"),
}


def sign(code):
    return unicodedata.lookup(f"EGYPTIAN HIEROGLYPH {code.upper()}")


class _Flat:
    """A fontTools pen that keeps each contour as a list of points, curves
    sampled - so a glyph becomes polygons shapely can push outward."""
    def __init__(self, glyphset, steps=12):
        from fontTools.pens.basePen import BasePen

        outer = self

        class P(BasePen):
            def _moveTo(self, p):
                outer.loops.append([p])

            def _lineTo(self, p):
                outer.loops[-1].append(p)

            def _curveToOne(self, a, b, c):
                p0 = outer.loops[-1][-1]
                for i in range(1, steps + 1):
                    t = i / steps
                    u = 1 - t
                    outer.loops[-1].append((
                        u**3 * p0[0] + 3*u*u*t * a[0] + 3*u*t*t * b[0] + t**3 * c[0],
                        u**3 * p0[1] + 3*u*u*t * a[1] + 3*u*t*t * b[1] + t**3 * c[1]))

            def _qCurveToOne(self, a, b):
                p0 = outer.loops[-1][-1]
                for i in range(1, steps + 1):
                    t = i / steps
                    u = 1 - t
                    outer.loops[-1].append((
                        u*u * p0[0] + 2*u*t * a[0] + t*t * b[0],
                        u*u * p0[1] + 2*u*t * a[1] + t*t * b[1]))

            def _closePath(self):
                pass

        self.loops = []
        self.pen = P(glyphset)


def _sign_shape(ch, f):
    """One sign as a shapely geometry in font units, y up."""
    import sys
    for p in (HERE, *HERE.parents):             # print-part's scripts
        q = p / "print-part" / "scripts"
        if (q / "svgpoly.py").is_file():
            sys.path.insert(0, str(q))
            break
    import svgpoly
    gs = f.getGlyphSet()
    gn = f.getBestCmap().get(ord(ch))
    if gn is None:
        raise SystemExit(f"  no glyph for {ch!r} ({unicodedata.name(ch, '?')})")
    fp = _Flat(gs)
    gs[gn].draw(fp.pen)
    return svgpoly._fill([lp + lp[:1] for lp in fp.loops if len(lp) > 2],
                         "nonzero")


def _signs(spec):
    """The sign row in canvas units, y DOWN, left edge at 0, its band's top
    at 0: (geometry, width). Quadrats stacked, words spaced, then bolded."""
    import shapely.affinity as aff
    from shapely.ops import unary_union
    from fontTools.ttLib import TTFont
    f = TTFont(SIGNS, fontNumber=0)
    em = f["head"].unitsPerEm
    out, x = [], 0.0
    for tok in spec.split():
        if tok == "_":
            x += (WORD - SIGN_GAP) * em
            continue
        parts = [_sign_shape(sign(c), f) for c in tok.split(":")]
        hs = [p.bounds[3] - p.bounds[1] for p in parts]
        need = sum(hs) + STACK_GAP * em * (len(parts) - 1)
        s = min(1.0, em / need)                   # shrink a stack to an em
        wq = max(p.bounds[2] - p.bounds[0] for p in parts) * s
        y = (em - need * s) / 2                   # centred in the em, from top
        for p, h in zip(parts, hs):
            b = p.bounds
            q = aff.scale(p, s, -s, origin=(0, 0))   # y down
            qb = q.bounds
            out.append(aff.translate(q, x + (wq - (qb[2] - qb[0])) / 2 - qb[0],
                                     y - qb[1]))
            y += (h + STACK_GAP * em) * s
        x += wq + SIGN_GAP * em
    g = unary_union(out)
    return g, em


def _outline(text_or_glyphs, font, em, gap_em=0.0):
    """[(path data in font units), x advance] for a run of characters, and
    the run's ink box in font units, y up."""
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.pens.recordingPen import RecordingPen
    from fontTools.ttLib import TTFont
    f = TTFont(font, fontNumber=0)
    upm = f["head"].unitsPerEm
    cmap, gs, hmtx = f.getBestCmap(), f.getGlyphSet(), f["hmtx"]
    runs, x = [], 0.0
    ink = [1e18, 1e18, -1e18, -1e18]
    for ch in text_or_glyphs:
        if ch is None:                              # a word break
            x += gap_em * upm
            continue
        gn = cmap.get(ord(ch))
        if gn is None:
            raise SystemExit(f"  {font.split('/')[-1]} has no glyph for "
                             f"{ch!r} ({unicodedata.name(ch, '?')})")
        bp = BoundsPen(gs)
        gs[gn].draw(bp)
        rp = RecordingPen()
        gs[gn].draw(rp)
        if bp.bounds:
            b = bp.bounds
            ink = [min(ink[0], x + b[0]), min(ink[1], b[1]),
                   max(ink[2], x + b[2]), max(ink[3], b[3])]
            runs.append((rp, x))
        x += hmtx[gn][0]
    return runs, ink, upm


def _path(g):
    """shapely -> one compound path's data. Exteriors one way round and
    holes the other, which is what nonzero needs to read a hole as a hole."""
    from shapely.geometry.polygon import orient
    out = []
    for p in getattr(g, "geoms", [g]):
        p = orient(p, sign=1.0)
        for ring in [p.exterior, *p.interiors]:
            c = list(ring.coords)[:-1]
            out.append("M" + "L".join(f"{x:.3f} {y:.3f}" for x, y in c) + "Z")
    return "".join(out)


def _bake(runs, k, dx, dy):
    """One compound path's data, every point already in canvas units.

    Font space is y UP and the canvas is y DOWN, so y is flipped here in the
    numbers - no transform attribute, which the house style does not use and
    the deck's reader would have to undo."""
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
    out = []
    for rp, x in runs:
        sp = SVGPathPen(None, ntos=lambda v: f"{v:.4f}".rstrip("0").rstrip("."))
        rp.replay(TransformPen(sp, (k, 0, 0, -k, dx + x * k, dy)))
        out.append(sp.getCommands())
    return " ".join(out)


def build(stem, signs, reading, meaning):
    import matplotlib
    latin_font = str(pathlib.Path(matplotlib.get_data_path())
                     / "fonts/ttf/DejaVuSerif-Bold.ttf")
    import shapely.affinity as aff
    # the signs: quadrats at the EM so they match the folder, the canvas
    # chosen to hold them, shrunk only if even 210 is not enough - then
    # bolded, and written out as plain path data
    g, em = _signs(signs)
    k = SIGN_H / em
    g = aff.scale(g, k, k, origin=(0, 0))
    b = g.bounds
    w = b[2] - b[0]
    W = next((c for c in CANVASES if w <= c - 2 * SIGN_SIDE), CANVASES[-1])
    if w > W - 2 * SIGN_SIDE:
        g = aff.scale(g, (W - 2 * SIGN_SIDE) / w, (W - 2 * SIGN_SIDE) / w,
                      origin=(0, 0))
        b = g.bounds
        w = b[2] - b[0]
    g = aff.translate(g, (W - w) / 2 - b[0],
                      SIGN_TOP + (SIGN_H - (b[3] - b[1])) / 2 - b[1])
    g = g.buffer(SIGN_BOLD, resolution=6)
    sign_d = _path(g)

    # the Latin: the file name, to the letter
    name = f"{stem}.svg"
    lruns, link, lupm = _outline(list(name), latin_font, None)
    lk = LATIN_H / (link[3] - link[1])
    lw = (link[2] - link[0]) * lk
    if lw > W - 2 * LATIN_SIDE:
        lk *= (W - 2 * LATIN_SIDE) / lw
        lw = (link[2] - link[0]) * lk
    lh = (link[3] - link[1]) * lk
    lx = (W - lw) / 2 - link[0] * lk
    ly = LATIN_MID - lh / 2 + link[3] * lk
    latin_d = _bake(lruns, lk, lx, ly)

    label = " ".join("".join(sign(c) for q in word.split()
                             for c in q.split(":"))
                     for word in signs.split("_"))
    desc = (f"Modern provisional Egyptian adaptation, intended meaning: "
            f"{meaning}. Transliteration: {reading}. Built from attested "
            f"words; not an ancient quotation. Sign sequence "
            f"{signs.replace(' _ ', ' / ')}. Hieroglyphs outlined from Noto "
            f"Sans Egyptian Hieroglyphs. Exact visible Latin text: {name}. "
            f"Both rows independently centered. Pure black filled paths, "
            f"transparent background; no live fonts, strokes, transforms or "
            f"raster images. Latin outlines from DejaVu Serif Bold.")
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:g}mm" '
           f'height="42mm" viewBox="0 0 {W:g} 42">\n'
           f'<title>{name}</title>\n<desc>{desc}</desc>\n'
           f'<g id="hieroglyphs" aria-label="{label}"><path fill="#000000" '
           f'fill-rule="nonzero" d="{sign_d}"/></g>\n'
           f'<g id="latin-text" aria-label="{name}"><path fill="#000000" '
           f'fill-rule="nonzero" d="{latin_d}"/></g>\n</svg>\n')
    out = OUT / name
    out.write_text(svg, encoding="utf-8")
    print(f"  {name:42s} {W:g} x 42   signs {w:5.1f} wide, Latin "
          f"{lw:5.1f} x {lh:.1f}")
    return out


def main():
    import argparse
    global OUT
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--stem")
    ap.add_argument("--signs")
    ap.add_argument("--reading", default="")
    ap.add_argument("--meaning", default="")
    a = ap.parse_args()
    OUT = pathlib.Path(a.out)
    OUT.mkdir(parents=True, exist_ok=True)
    if a.stem:
        build(a.stem, a.signs, a.reading, a.meaning)
        return
    for stem, spec in INSCRIPTIONS.items():
        build(stem, **spec)


if __name__ == "__main__":
    main()
