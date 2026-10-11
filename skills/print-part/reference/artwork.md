# Artwork and text on a part

Three modules turn drawings and writing into geometry a part can be cut with.
All of them return **shapely** geometry in mm; extrude it and subtract it.

| module | what |
|---|---|
| `svgpoly.py` | an SVG -> one shapely geometry, scaled to a height, a width or a fixed mm-per-unit |
| `svgmark.py` | find the clear area of a face, fit the art into it, cut it in - flat or on any plane |
| `textsvg.py` | text in any font -> an SVG of outlines (rows or upright columns), sized by the em |

## svgpoly - reading a drawing

```python
import svgpoly
art = svgpoly.load("mark.svg", height=40.0)          # ink 40 mm tall
art = svgpoly.load("mark.svg", width=60.0)
art = svgpoly.load("mark.svg", scale=0.2)            # 0.2 mm per SVG unit
```

- **Painter's model.** Dark paint is unioned, light paint is subtracted, in
  document order, fill before stroke. A shape drawn as `fill="white"
  stroke="black"` is an outline, not a slab - "has a fill" does not mean
  "is material".
- **Compound paths are read one subpath at a time and filled by the SVG's
  own `fill-rule`** (nonzero or evenodd), by winding number over the noded
  arrangement. Outlined text arrives as ONE `<path>` per line; sampled as one
  curve, the sampler walks straight from the end of each glyph to the start
  of the next and the result is slivers. A counter in a letter is a hole, a
  dot inside a ring is ink again, overlapping strokes of one sign are not
  cancelled.
- **Sampling is by length** (`CHORD_MM`, one point per that much path at the
  final size). A fixed number of points per path was the real resolution
  ceiling, not the stroke width.
- **`min_stroke`** is a floor in mm at the final size and applies to
  STROKES only. Filled artwork gets no help from it - thicken fills with an
  outward `buffer()` (round joins: mitred ones throw spikes that extrude
  into non-volumes).
- **Cached.** In-process by file and modification time; across processes
  on disk under `<repo>/tmp/.cache/svgpoly`, keyed on the SVG's bytes, the
  module's own source and the arguments, stored as WKB (exact float64). A
  multi-process build stops re-reading unchanged drawings. `NO_CACHE=1`
  skips it.
- `scale=` exists for SETS: fitting each drawing to a height gives each a
  different scale because their inks differ. One `scale` for all keeps a
  sign the same size everywhere.

## svgmark - putting it on a part

```python
import svgmark
poly = svgmark.region(mesh, z_face, clear=1.0, axis=2)   # the clear face
art, (w, h) = svgmark.fit(svgpoly.load(svg, height=1), poly, align="center",
                          margin=3.0)
m = cad.diff(m, svgmark.cutter(art, z_face, depth=0.6))
m, (w, h) = svgmark.engrave_plane(m, svg, centre, normal, up, height,
                                  depth=0.5)               # any face
```

- **Measure the clear area off the part** (`region`: the section just below
  the face minus the section just above it). Deriving it arithmetically
  went wrong twice - a width used where a length was meant put the mark
  under a component.
- `engrave_plane` builds a right-handed basis from (normal, up), so art on a
  tapering or tilted face stays upright and unmirrored.
- Engrave while a part is still square to an axis and tilt afterwards.

## textsvg - writing

```python
import textsvg
r = textsvg.render(["first line", "second"], font=path, out="t.svg")
art = svgpoly.load(r["path"], height=r["mm"](6.0))      # 6 mm EM
r = textsvg.render([sentence], out="c.svg", down=True)    # a column
```

- **Size by the em, not the ink**: `r["mm"](em)` converts a wanted em into
  the ink height `svgpoly` needs, so a line of short signs is not blown up
  to the size of a line of tall ones.
- `down=True` writes a column with every glyph UPRIGHT and centred on the
  axis - not a row rotated 90 degrees.
- Missing glyphs are reported, not silently dropped.
- `EGYPTIAN` is the macOS hieroglyph face; any TTF/OTF path works.

## Fitting many drawings into lanes

When a set of drawings has to share a face:

- **Solve sizes from a linear model, not by building geometry in a loop.**
  At scale `s` a column is `a*s + c` wide and `b*s + d` tall; `c` and `d`
  are the parts that don't scale (fixed gaps, the bold outline). Measure
  once, solve directly. Iterating by rebuilding geometry cost 98% of one
  generator's run time.
- Let the drawing that doesn't fit give way (its own smaller scale) rather
  than shrinking every other one to suit it.
- **Pin the layout once the user likes it** - an explicit ordered list, not
  "name order", so a new file sorting into the middle cannot move the rest.
