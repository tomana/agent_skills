"""Text -> an SVG of glyph OUTLINES, so svgpoly/svgmark can engrave it.

    import textsvg
    r = textsvg.render(["\U000133B4\U00013000"], out=tmp/"line.svg")
    art = svgpoly.load(r["path"], height=r["mm"](7.0))

WHY NOT DRAW TEXT DIRECTLY. Everything else in this tree becomes a shapely
polygon by way of svgpoly: the painter's model, the minimum stroke floor in
mm at final size, the adaptive sampling. Text that went its own way would
have to grow all of that again and would drift from it. So this does one
thing - turns characters into path data - and hands the result to the
machinery that is already right.

THE SIZE IS THE EM, NOT THE INK. svgpoly.load() scales artwork so its INK is
`height` tall, which is the correct rule for a drawing and the wrong one for
type: a line of glyphs that happen to be short would come out as big as a
line of tall ones. So render() reports the ink's height in font units and
`mm(em)` converts a wanted EM size into the ink height that produces it.
Every line in a block then shares one scale, which is what makes it read as
writing rather than as a row of pictures.

ROWS OR COLUMNS. `down=True` writes each line as a column, one sign under
the next, each centred on the column's axis. The SIGNS STAY UPRIGHT - the
line is turned, not the glyphs, which is what a stela does and is not what
you get by rotating a row by ninety degrees. It is also the only shape that
fits down the side of something long and narrow.

MISSING GLYPHS ARE REPORTED, NOT DROPPED SILENTLY. A font without the block
you asked for renders nothing at all, and nothing at all is indistinguishable
from a mark that failed to cut.
"""
import pathlib

# macOS ships this; it is the only Egyptian Hieroglyphs face in the system
# font folder. Keep it a default rather than a constant - the caller can
# point at any TTF/OTF.
EGYPTIAN = ("/System/Library/Fonts/Supplemental/"
            "NotoSansEgyptianHieroglyphs-Regular.ttf")

SPACE = 0.28            # of an em, when the font has no space glyph. The
#                         hieroglyph faces generally do not: the block is
#                         written without word division and a word space is
#                         a modern reading aid.
LEADING = 1.45          # line to line, in ems


def render(lines, font=EGYPTIAN, out=None, leading=LEADING, align="left",
           down=False):
    """Lay `lines` out as outlines and write an SVG. Returns a dict:

        path     the file written
        mm(em)   ink height in mm for a wanted EM height in mm
        ink      (x0, y0, x1, y1) in font units, y UP
        aspect   width / height of the ink
        missing  characters the font has no glyph for
    """
    from fontTools.ttLib import TTFont
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.boundsPen import BoundsPen

    f = TTFont(font, fontNumber=0)
    upm = f["head"].unitsPerEm
    cmap = f.getBestCmap()
    gs = f.getGlyphSet()
    hmtx = f["hmtx"]
    step = leading * upm

    placed, missing = [], []            # (path data, x, y) in font units
    ink = [1e18, 1e18, -1e18, -1e18]
    extents = []                        # each line's run, for alignment

    for n, line in enumerate(lines):
        # where this line starts. A row steps DOWN the page per line, a
        # column steps ACROSS it.
        ox, oy = (n * step, 0.0) if down else (0.0, -n * step)
        run, items = 0.0, []
        for ch in line:
            gn = cmap.get(ord(ch))
            if gn is None:
                if not ch.isspace():
                    missing.append(ch)
                run += SPACE * upm
                continue
            bp = BoundsPen(gs)
            gs[gn].draw(bp)
            adv = hmtx[gn][0] or SPACE * upm
            if bp.bounds:
                sp = SVGPathPen(gs)
                gs[gn].draw(sp)
                d = sp.getCommands()
                if d:
                    bx0, by0, bx1, by1 = bp.bounds
                    if down:
                        # centred on the column's axis, one sign per em cell
                        items.append((d, ox - (bx0 + bx1) / 2, oy - run,
                                      bx0, by0, bx1, by1))
                    else:
                        items.append((d, ox + run, oy,
                                      bx0, by0, bx1, by1))
            run += upm if down else adv
        extents.append(run)
        placed.append(items)

    widest = max(extents) if extents else upm
    body = []
    for run, items in zip(extents, placed):
        # alignment only means anything along the writing direction, and for
        # a column the writing direction is down - so it is left alone.
        shift = 0.0 if down else {"left": 0.0, "center": (widest - run) / 2,
                                  "right": widest - run}[align]
        for d, x, y, bx0, by0, bx1, by1 in items:
            x += shift
            body.append(f'<path d="{d}" '
                        f'transform="translate({x:.2f},{y:.2f})"/>')
            ink[0] = min(ink[0], x + bx0)
            ink[1] = min(ink[1], y + by0)
            ink[2] = max(ink[2], x + bx1)
            ink[3] = max(ink[3], y + by1)

    if ink[0] > ink[2]:                         # nothing drew
        ink = [0.0, 0.0, upm, upm]

    # The whole block is flipped once, at the top: font space is y-UP and SVG
    # is y-DOWN, and flipping each path instead would put the flip inside the
    # translate and move every glyph to the wrong place.
    x0, y0, x1, y1 = ink
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" '
           f'viewBox="{x0:.2f} {-y1:.2f} {x1-x0:.2f} {y1-y0:.2f}">'
           f'<g transform="scale(1,-1)" fill="#000000" stroke="none">'
           + "".join(body) + '</g></svg>')

    out = pathlib.Path(out) if out else pathlib.Path("text.svg")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(svg, encoding="utf-8")

    h_units = y1 - y0
    return {"path": out,
            "mm": lambda em: h_units / upm * em,
            "ink": tuple(ink),
            "upm": upm,
            "rows": len(lines),
            "aspect": (x1 - x0) / h_units if h_units else 1.0,
            "missing": missing}
