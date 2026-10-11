---
name: fixture-sets
description: Design a SET of 3D-printed fixtures that work together - plates that fill a container (crate, tub, drawer, tray) split to fit the printer's bed, holders for devices, bolt-on accessories, a second level standing on legs, engraved artwork and inscriptions - with one module that owns every position, assembly previews, interference checks, and a regression loop (frozen form, output fingerprints, exact caches, parallel rebuild) that keeps the output still while the code changes and makes iterating fast. Use when a project is many cooperating printed parts rather than one. Builds on print-part; read that first.
---

# fixture-sets

`print-part` is how one part is made: a script, its checks, its plate. This
is how **many parts that have to agree** are made - and kept agreeing while
the user changes their mind, one annotated screenshot at a time.

The method came out of one project with many cooperating parts: a container
fitted with bolt-together plates that hold several devices and their power,
with a second level standing on top. The traps below are the ones that cost
time there.

## The shape of a project

```
inventory.toml            every measured thing: size, where the number came from, confidence
<node>/
  layout.py               THE layout owner: where everything is, computed, imported by all
  assemble.py             previews of the whole set; --rebuild runs every generator
  freeze.py + FROZEN.json the frozen FORM of the main parts (see "Keeping the output still")
  <part>/<part>.py        one generator per printed part; writes its STL beside itself
  <part>/...              bolt-on accessories, holders, a deck, its legs
tags/                     artwork: marks, figures, inscriptions (SVG), and their generators
```

- **The folder tree is the assembly tree.** A generator writes flat into its
  own folder; the node above assembles what is below it.
- **Generated meshes are not committed** - the script is the archive. Commit
  only what a physical test was read against (a printed gauge, a coupon).
- **Raw vendor files never go in git** if they are anyone's property. A
  generator that needs them degrades gracefully (falls back to a measured
  box) when they are missing on a fresh clone.

## One definition of every position

Every bug class that recurred came from a position written down twice.

- The layout module owns positions as **functions**: `bay_at()`,
  `board_mesh()`, `leg_xy()`, `free_bands()`. Generators import them; a part
  never re-derives where its neighbour is.
- **Derive from measured geometry, not typed numbers.** Free floor is the
  container's inside minus what stands on it, computed from the real meshes
  (`bounds`, sections) - typed clear areas were wrong twice.
- **Orientation is part of the definition.** A component turned 180 degrees
  in one script and not another produced a clash check that stayed silent,
  because it checked the unturned envelope.
- When a number is derived elsewhere and cannot be imported (an import
  cycle), keep it as a constant in the owner AND assert it in the module
  that knows the real value, so the two cannot drift without a failure.
- **Pin what the user approved.** Once a layout is liked ("don't change the
  ones that are there"), replace "computed order" with an explicit list, so
  a new input cannot move it.

## Plates that fit the bed

- Split along lines that carry no load, joined by **lap joints with M3 nut
  traps** (pocket on the underside, screw from above, or the reverse when
  only one side can be reached). Count the stack: lap + web + nut -> screw
  length, and print it.
- **Bridge, don't support.** A lap over air gets thin **sacrificial ribs**
  under it, and a collar under every screw hole in a lap (spaghetti forms
  exactly at the hole). Check every rib stands in air, under a lap, unioned
  in - and walk every free edge for gaps.
- **Openings in a wall want an arch**, not a flat roof.
- **Decide the print orientation, then taper the overhangs it creates**: a
  45 degree wedge under any face that would be a ceiling. A wedge that would
  run past the part's edge is cut there and stands on the bed. Then re-check
  that every hole the wedge sits over is still reachable - ray it.

## Holding devices

- `inventory.toml` carries every device's size, its `source`, and a
  `confidence` (`measured`, `datasheet`, `estimate`). Generators refuse to
  run on an unmeasured device rather than inventing a default.
- **Fit coupons before plates**: cut the real holder out of the real plate
  at the device's corner and print that. Correct the inventory from what
  the coupon says, then rebuild.
- **Ports first.** Build the port spans of each side from the device's
  drawing, and let holders only occupy what is left. A holder that blocks a
  port looks fine in every view except the one where a cable goes in.
- A holder that must come out cleanly pulls straight up: posts and corner
  grips, no springs (a leaf fused along its base bends about its HEIGHT,
  not its length - the strain was 8x the estimate).

## A second level

A deck standing on legs over the first level:

- **Legs go where the floor is free**, which the layout module computes as
  bands; size the legs to the band (girth, plinth) and solve their HEIGHT
  from what the deck must clear - then let the user override it with a
  plain number when they want a look ("as tall as the largest").
- **Sockets are the real shape, subtracted**: the leg's tip grown by a fit,
  not a square indent. A deck lowered onto a tapered leg can follow the
  taper all the way; a SLEEVE cannot (its bore must pass the widest part).
- **Nothing penetrates the device surface** - blind sockets; the depth comes
  from bosses under the plate. Bosses on one side and rails on the other
  mean the part cannot lie flat - pick the print orientation deliberately
  (often standing on an edge) and taper for it.
- A bolt up the middle and a plinth at the foot make a slender leg sturdy.

## Artwork

`print-part/reference/artwork.md` has the tools (`svgpoly`, `svgmark`,
`textsvg`). What a set adds:

- Marks go on **measured clear areas**, one per plate, cut while the face is
  square to an axis.
- **One scale for a set of drawings**, solved from a linear size model; the
  one that does not fit its slot gives way alone.
- Columns of writing go in lanes BETWEEN hole columns; overlapping a hole is
  allowed when the user says legibility comes first - but report the area.
- New drawings in a house style: `scripts/make_inscription.py` (Egyptian
  hieroglyphs by Gardiner number, quadrats in Manuel de Codage, the caption
  outlined in DejaVu Serif Bold, all coordinates baked).

## Checks that bite

- **Rays, not points**, for "is this hole open": a bundle of rays down the
  axis. Point probes and boolean intersections both lied (manifold3d invents
  volume on coplanar faces; batched differences silently skip cutters).
- `real_overlap` for clashes, with a tolerance that a touching contact
  stays under and a real collision is far over - and **prove the check can
  fail** by running a case that must clash.
- Touching is not fusing: unions across a shared plane need a bite (0.4 mm).
- Every check prints its numbers; `ok &= ...` and a non-zero exit. A check
  that cannot fail is decoration.

## Keeping the output still

The user will ask for refactors and speed while the design is settled.

1. **Freeze the form** of the main parts (`freeze.py`): a signature of each
   part that survives retriangulation - volume, bounds, Euler number, hole
   count, areas of a few dozen sections. Run it on every rebuild as an
   ALARM; rewrite it (`--write`) only when a change was meant.
2. **Fingerprint every output** (`scripts/fingerprint.py save` / `compare`):
   volume, area, bounds, counts and a hash of the rounded vertex set, for
   every generated STL. **First show two plain builds match** - a
   fingerprint of a non-deterministic build means nothing.
3. Reports matter as much as meshes: diff a generator's printed output with
   caches on and off (`NO_CACHE=1`).

## Making iteration fast

Profile before touching anything (`cProfile` with a WARM environment - a
fresh `uv` env's first import is ~50 s and drowns everything). What was
found, every time:

- **Repeated work, not slow work.** The same drawing parsed 982 times at
  every trial scale; a component model rebuilt 1922 times; a check asking a
  ray cast per 0.25 mm step. Fix the repetition before the algorithm.
- **In-process memo** for pure builds - and hand out COPIES of meshes,
  because callers move what they get.
- **Disk cache across processes** (`scripts/diskcache.py`): an iteration is
  many processes (generators, freeze, previews), each re-reading the same
  unchanged inputs. Key on the INPUT BYTES, the code that interprets them,
  and the arguments; store exactly (WKB for shapely, float64 arrays for
  meshes); write atomically; `NO_CACHE=1` to bypass.
- **Batch ray and containment queries** - one call with all points.
- **Run independent generators in parallel** (`scripts/run_parallel.py`):
  they write only their own folders and import each other's code, not each
  other's outputs. The slowest one becomes the whole wait.
- In zsh, `cmd $f` does NOT word-split - `f="--a --b"` passes one argument.
  Use `${=f}` in timing loops, or a mode fails silently in every one.

## Showing it

- Previews with **name plates and a legend**, a compass, rulers: the user
  marks up screenshots and sends them back. Numbered tags, not long labels,
  so plates never overlap.
- The user previews STLs in the OS (macOS Quick Look caches by file - reset
  it after overwriting).
- For the finished thing, a hero render: `scripts/hero_render/render.py`
  turns a slicer export into a monumental Blender render (black glass, low
  sun found by ray sweep so the part's edge clips it into a flare, haze
  that thins with height, people for scale, glowing relief floors if the
  part has engraving).

## Working with the user

- They work in annotated screenshots and photos of prints. **Read the
  marks literally** - "a rail parallel to the lip" is ONE rail, across.
- Put their reason and the date next to every number they set. The script
  becomes the design history.
- When a request would undo something they approved, say so in a sentence
  and do it; when two readings lead to different work, ask.
- When they correct you, fix it plainly and keep going.

## Scripts

| script | what |
|---|---|
| `scripts/fingerprint.py` | save / compare fingerprints of every STL under a root |
| `scripts/run_parallel.py` | run generator scripts concurrently, report each one's time and status, fail on any failure |
| `scripts/diskcache.py` | exact on-disk cache for shapely geometry and trimesh meshes, keyed on input bytes + code + args |
| `scripts/make_inscription.py` | hieroglyph inscription SVGs in a fixed house style |
| `scripts/hero_render/` | slicer export -> monumental Blender render |
