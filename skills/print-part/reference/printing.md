# Printing

## Beds

| printer | bed | keep pieces within | plate margins |
|---|---|---|---|
| Bambu A1 Mini | 180 x 180 | **<= 172** in X and Y (a 177.5 mm piece produced G-code the nozzle couldn't reach) | 4 mm |
| Creality K1 Max | 300 x 300 | ~290 (not measured) | 5 mm |
| Bambu A2L | 330 x 320 (325 tall); one nozzle; a bed slinger (prop tall parts on small footprints) | not measured | - |

Say **which 3mf goes to which printer** when there is more than one.

## Material and settings (PETG default)

- Walls 4, **40 % gyroid** infill, top 5 / bottom 4 layers, **supports off** (design them in instead).
- Hollow closed shells: 0 % sparse infill, and never removable support inside a closed volume (it can't come out).
- PLA is fine for jigs, templates and coupons.

## PETG first layer

When the first layer won't stick or strings:
- clean the plate (dish soap + water, then isopropyl), textured PEI works best for PETG;
- slow the first layer down (~20-30 mm/s) and raise the bed a little (~75-85 C);
- a thin glue-stick layer as release/adhesion on smooth plates;
- check the Z offset / first-layer squish.

## Bridge, don't support: sacrificial rails

A lap whose underside sits off the bed grows tree support under the whole lip (and over where the neighbour sits),
and it has to be picked off a face that must then seat flat. Instead give the lap **sacrificial rails**: thin walls
standing on the bed under it, necked where they meet it, so its underside is a bridge between the part's body and
the rail. Print with supports OFF (and in BambuStudio `bridge_no_support = 1`, or it props bridges too) and a brim.
The recipe, settled after three prints:

| | value | why |
|---|---|---|
| rail base | **1.2 mm** (3 lines) | 0.8 peeled off the bed mid-print; 1.6 had to be levered off |
| neck, edge rail | **0.8** (2 lines) | the far anchor of a bridge takes the lap's weight; one line did not hold |
| neck, middle rail and collars | **0.4** (1 line) | under a span carried at both ends one line is enough and comes away cleanest |
| neck height | **3.0 mm** | the slicer lays 3 lines, then 2, then 1 |
| bite into the lap | **0.2 mm** | or the rail only touches the lap and isn't joined |
| rails per lap | **2**: edge and centre line | one left a single long span and a stringy underside; two halve every span |
| collar under each screw hole | ring 0.8 thick, 0.4 off the bore | a bridge with a HOLE in it has nothing to carry the lines that run into the hole |

- **The neck decides whether it snaps, not the base**: make the base whatever holds the bed, the contact whatever
  breaks.
- **Nothing sacrificial in a screw's path**: subtract every bore back out of the rails.
- **A collar must not touch its rail** - touching, they come off as one lump. Check the gap and print it.
- Rails are PRINT ONLY: grow them only into the file you print (a `--no-sacrificial` flag for the bare part), so every
  fit and clash check runs on the bare part, and probe each rail for air beneath and a lap above (a rail buried in the body costs nothing and nothing
  would ever tell you). Cost: minutes and a few grams on a multi-hour plate.
- **Test the bridge first**: a 1 cm slice of the real laps, longest span first, cut FROM the plate (8 min against
  2.5 h). PLA stiffens under the fan almost at once and 18 mm is routine; PETG stays rubbery, so max part cooling and
  a slow bridge, and expect sag on the first bridge layer - which is a mating face. Scrape it or print in PLA.

## Slicing headless

A headless slicer run looked fine but **did not resolve the profile inheritance**: the bundled vendor profiles are
stubs that `inherit`, and a profile given by path silently falls back to compiled-in defaults (PETG came out as PLA
with the wrong speeds; a 2 mm3/s volumetric cap made estimates ~4x too long). Flatten the profiles first -
`bambu-k1max-slicing` does it (`flatten_profile.py`) and checks the flow in its banner. Otherwise hand over the 3mf
(laid out, checked) + the settings above, and let the user slice in the GUI where they see the preview.

## Outputs

- `export(m, name, out)` writes `<out>/<name>.stl`, on the bed, flat in `out` - generated parts sit beside the
  script that makes them, so the folder tree is the assembly tree. `world=True` adds `<name>_world.stl` (assembly
  coordinates). For an `stl/` folder per part, pass `out/"stl"`. **STL is canonical** - 3mf transfers between tools
  have dropped parts.
- **An assembly gets ONE `<thing>_assembled.stl`**: every part in place, as separate shells, for looking at - never
  sliced. Fewer files than a `_world` copy of every part. A script that needs a part in place loads its print STL
  and moves it back: the print mesh is a moved copy of the placed one, so solve the rigid motion once
  (`trimesh.registration.procrustes(print_vertices - bounds_min, placed_vertices, reflection=False, scale=False)`)
  and keep the matrix in a layout file.
- `3mf/<plate>.3mf` - one per plate, parts already placed.
- Pictures: assembly render, section, plate render (`blender-render` skill).
