# Verification - the checks every generator prints

Numbers first, pictures second. Each check below is a few lines with `scripts/cad.py`.

## Per part

```python
report("bracket", m)          # extents, watertight, bodies, fits the bed
```
- **Bed fit**: the piece's X and Y must fit the usable bed (see `printing.md`). Z is rarely the limit.
- **Watertight**: an open mesh slices empty or badly.
- **Bodies = 1**: a boolean that cut a part in two, or a support that ended up floating. Keep only the largest body
  if a stray sliver appears (`max(m.split(), key=lambda b: b.volume)`), but find out why first.

## Clashes with neighbours

```python
worst = worst_overlap(printed_parts, neighbours)             # mm3, 0 when clear
worst_old = worst_overlap(printed_parts_old_version, neighbours)
print(f"clash {worst:.1f} mm3 (old version {worst_old:.0f} mm3 - the check bites)")
```
- Model the neighbours you must clear (rails, panels, walls, cables, the device) as simple boxes in **world
  coordinates**. `export(..., world=True)` also writes a part's `_world.stl` so any other script can load it.
- Where two parts lie flat against each other, use `real_overlap()`: a plain intersection invents volume on coplanar
  faces (see `gotchas.md`). Contact noise where parts are meant to touch stays under ~1 mm3; a real collision is
  thousands - set the tolerance between and say why it isn't zero.
- Run the check on the known-bad variant too. A check that returns 0 for everything proves nothing.
- Touching is fine (0 volume); the check is intersection volume, not contact.

## Holes and screws

```python
axis_open = not solid_at(part, [(x, y, z)])[0]           # the bolt axis is empty ...
wall_ok   = solid_at(part, [(x + r + 2, y, z)])[0]       # ... and there is material beside it
bolt_length(stack=22, engage_min=6, engage_max=9)        # -> [(30, 8.0)]: M6x30 goes 8 mm past the stack
```
- Probe the axis through **every** part the screw passes (bracket, plate, board): one missed hole = a part
  that can't be assembled.
- **Rays, not points**, once holes matter: a point on the axis sits in the one place that reads open whatever else
  is left. Fire a bundle of rays at several radii down the axis and require every one clear - that was the check
  that agreed with the printed part when point probes and intersections both said six solid holes were fine.
- **Never probe ON a boundary** (a point on a boolean face reads neither in nor out): go 0.5-1 mm into the material.
  **Never probe on a screw axis** when testing the web beside it. **Compute a probe's position at the height you
  probe** - on a drafted wall, a y taken from the base put a probe 10 mm outside the part.
- `bolt_length`: *stack* = everything under the head; *engage_min* = the tip must get through the nut / insert /
  slot lip; *engage_max* = where it bottoms out (T-slot depth, blind hole). Include the washer. Tell the user the
  window and which standard length fits, and what changes it (a thicker board, a washer).

## Sections and outlines

```python
sec = section(m, origin=[x, 0, 0], normal=[1, 0, 0], drop=0)   # shapely polygon in (y, z)
```
- Plot a section through the joint that matters (a bracket and its screw, a lap joint, a tunnel with its
  supports). Colour each part, label gaps in mm. Users catch design errors in these pictures fast.
- For templates and jigs: compare the traced outline with the intended one -
  `outline.symmetric_difference(target).area` should be ~0 (it was 0.14 mm2 for a traced saw line).

## Plates

`plate.write_plates` prints bounds and the boolean overlap between parts on each plate. Bounding boxes lie for
L-shaped parts nested into each other - the boolean is the real test.

## Check the file, not the mesh

- The slicer reads a float32 STL; `report()` reads float64 in memory. A part was watertight in memory and not on disk
  three times. **Export, reload, compare the Euler number.**
- **Assert ONE body** - `report()` prints the count, and a part broken in two still reads watertight.
- **A bad case can be impossible** - say so rather than weakening the check until it passes. A check that cannot tell
  the cases apart is a SANITY check: label it, don't claim it bites.
- **Bisect the feature flags** (`build(nuts=False)`, `build(walls=False)`): two bugs localised in minutes that reading
  could not find.

## Freeze the form before refactoring

"It still passes its own checks" is not "it still makes the same part". Record what survives re-triangulation -
volume, bounds, body count, Euler number, a few dozen section areas, every fastener centre - and compare on every
rebuild; rewrite the record only when a change was meant. It caught two real mistakes in a clean-up that removed
~700 lines. For many parts at once, see `fixture-sets` (`fingerprint.py`).

## The assembly is the deliverable

When parts belong to an assembly, rebuild the assembly after changing any one of them and say what it shows -
`cad.assemble_up()` runs the nearest ancestor `assemble.py`. A part that passes its own checks and breaks the
assembly has still broken it. The assembly preview is for looking at; never slice it.

## Say what wasn't checked

A number that was assumed (a nut's thickness, a slot's lip, a board's real thickness) goes in the part doc as an
assumption, with how to verify it (calipers, a coupon).
