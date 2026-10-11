# Design patterns that worked

## Fasteners

- **Socket head cap screws** (ISO 4762), sunk in a counterbore or proud. **M2.5** electronics, **M3** general
  printed joints (often into heat-set inserts), **M4** heavy parts, **M6** into aluminium T-slot profile with
  T-nuts. **Brass hex standoffs** for boards and floating panels.
- Printed hole sizes are in `cad.HOLES` (clearance, counterbore, nut trap). The M2.5-M4 rows are proven in PETG;
  print a coupon before relying on a new size.
- **Socket head, not countersunk, in printed parts**: a counterbore clamps flat and tolerates slightly misplaced
  holes; a countersink cone wedges the plastic apart (splits PETG, worst when the hole runs along the layers), creeps
  loose and over-constrains two printed parts. Countersunk only for parts under ~5 mm thick or flush onto wood/sheet.
  Shopping: "hex head" means an outside hex - search "socket head cap screw" / ISO 4762 / DIN 912.
- **Nut traps and heat-set inserts over glue**: demountable beats permanent. Glue is fine for flat plates onto a
  printed frame.
- **Screw length is a window, not a guess**: compute it (`bolt_length`) from the stack and where the tip must
  land. Into 8 mm T-slot (9 mm deep): tip 6-9 mm past the face.
- **Design for the screws on hand**: ask the longest length the user keeps of each size (a common answer: M3 up to 30,
  M2.5 up to 25). When a stack is too thick, **counterbore deep** so the head sits down inside the part - a Ø6
  counterbore 18 mm deep lets M3 x 25 hold a 30 mm thick part to the one below. Say the exact length in the doc.
- **Share screws between parts** when they meet: put one part's arm over the other's bracket so one screw clamps
  both. Halves the hardware and aligns the parts. Move brackets toward corners if that's where the other part is.

## Jigs instead of measuring

- **Spacer sticks with locators**: printed corner pieces get a small square boss on each arm end; the spacer
  sticks have an open slot at each end that drops over it (0.3 mm clearance). Lay corners + spacers on the sheet
  and the gap and the line set themselves - trace the outer edge and mark the drill holes through the parts.
- **The printed part is its own template**: make its outer edge equal the cut line of the sheet it holds, so
  tracing it gives the saw line.
- **Marking templates** in segments (seams away from notches and holes) when the outline is bigger than the bed.
- A 1:1 guide PNG/PDF with the sheet, the parts in place, the cut line dashed and the drill points marked.

## Big parts

- **Split into bed-sized pieces**: half-lap + locating pin/peg, or a wrap-around lap (lip over, tongue, lip under)
  that slides together in one direction.
- **Stagger the seams like brick bond** between rows so each piece bridges a seam of the other row.
- **Put seams in plain material**: not through a hole, a support or a boss (a seam can cut them loose).
- **Thread pieces onto metal stock** (aluminium angle, flat bar) through closed tunnels: the metal is the spine,
  the prints are sleeves. A test slice of the tunnel first.
- **Nest L-shaped parts**: two per plate in opposite corners, their empty insides overlapping on the diagonal
  (`plate.nest_pair`).
- Derive **scale models** (1:4 minis) from the full-size script with a flag, never by hand.

## Overhangs and tunnels

- **Break-away "mushroom" supports**: rows of small caps on thin necks under a tunnel roof, with gaps between.
  Push the metal through and they snap off in any direction. Proven in PETG on a tunnel test print.
  Keep them off seams.
- Orient so gussets and webs lie **on the bed**, not in mid-air (the worked example had it wrong at first).
- 45-degree gussets stiffen brackets a lot and print without support.

## Fits and clearances (PETG, 0.4 mm nozzle)

- Drop-in panel in a frame: 2 mm reveal per side (proven).
- Sliding fit slot over a boss: 0.3 mm per side (design value - print a coupon).
- Part against a cut sheet edge (MDF, plywood): 0.5 mm (design value; hand-sawn edges vary more).
- Overlap solids 0.3-0.5 mm where they join, never exactly coplanar (see `gotchas.md`).

## Coupons, gauges, fit slices

Before a long print: a thin slice through the critical fit (a tunnel, a lens window, a screw boss), a few
minutes each. Print long gauges diagonally. Keep coupons thin - they measure, they don't carry load.

## Gauge first, ONE profile

- A flat two-layer section gauge (0.4 mm) costs minutes; the part it tests costs hours. Build both from **one
  profile function**: the gauge extrudes it thin, the part sweeps it, and a check compares the profile's area with
  a section of the solid. If they ever disagree, one of them has drifted.
- **Anything that runs the part's whole length belongs in the profile**, not cut in afterwards. A rebate cut into
  the part shows up as the part being short of its own gauge by exactly that feature's section area - the number
  names the feature.
- On a drafted wall a two-layer tab reads a corner AT the floor; a 3 mm tab reads it 3 mm up.
- The smallest gauge tab that already fits is an upper bound, not a reading. Round the model the safe way (a model
  corner rounder than the real one keeps everything clipped to it clear), or print a finer gauge.

## Derive numbers, don't choose them

- A derived number (a wall minus its overhang minus the clearance; a floor = rebate + nut pocket + web) moves when
  an assumption moves, and a check notices. A typed one doesn't.
- **Derive a cut plane from what has to fit** ("the span the board lands in, measured from the wall"), not from a
  fraction of the width read off a sketch.
- **State the datum with the figure.** "8 mm from the edge" was three different numbers depending on which edge.
- **Two measurements of the same object will disagree.** Design to the envelope (the larger of each axis) and let
  the difference become slack instead of a part that won't go in.
- **A deliberate over-estimate is safe for what it guards and costs everything downstream.** Mark it, and say what
  it currently costs.

## Splitting and joining (more)

- **Split where a surface would need support** rather than adding support: one cut took a part from 1.6 h of
  support to 4 min, and 10 h to 7 h 20 m in total.
- **Locate halves with half-sphere domes.** A domed socket opens at the bed and closes to a point, so it needs no
  support inside; a square mortise has a flat roof.
- **Sink nuts from the face that lies on the mating part**: nothing protrudes, and the screw goes in from the side
  where a driver fits. In a vertical wall cut the hex **point up** - printed standing, it roofs itself. Keep
  >= 2 mm of web between a pocket and whatever bears on the other side; that web is what the screw pulls against.
- **One plate laps, the others are lapped.** A plate whose bed outline comes out a plain rectangle has its joints
  the right way round; a tongue hanging off its box is the tell that it doesn't.

## Holding devices by their ports

- **Put every connector's position in a table** and place holders only in the clear runs across every variant of
  the device. Corners are not automatically clear - the biggest free run can be past the last connector.
- **Read vector drawings exactly** (PyMuPDF `page.get_drawings()`; a page may be stored rotated). Outlined text
  gives nothing: say which half could not be read, and make an unverified placement **announce itself** in the
  check output with the one measurement that would settle it.
- **A box standing on a drafted floor is attached at its base and nothing else** - its vertical face pulls away
  from the wall as it rises. Sweep a section whose wall-side edge follows the draft.
- **A plug is bigger than its socket**: leave ~40-45 mm of run in front of USB-C / IEC leads. A device against a
  wall passes every geometric check and cannot be cabled.
- **Openings in a wall want an arch**: a flat top is one bridge the full width; an arc closes it gradually (a
  37 mm opening with a 9 mm rise bridged 7 mm). A notch for a card or a fingernail starts AT the floor.

## Beams and springs

- **Before a beam formula, point at the fixed end.** A leaf fused along its whole base bends about its HEIGHT, not
  its length: a "1.2 % strain" leaf was really 8.8 % and snapped in the hand. With no room for a long enough arm,
  make it rigid and print the slack it leaves ("loose by 4 mm" beats a part that pretends).

## Coupons (more)

- **Cut a coupon out of the real part** with an intersection; never rebuild it from the same constants - a coupon
  that re-derives its geometry can agree with the drawing and disagree with the part.
- **Crop along the axes it isn't testing, keep the proportions on the ones it is** (cut a floor away from below so
  every feature keeps its height). A coupon that is correct but looks broken is broken to the person trying it.

## Heavy and powered things

- **Retention: a rear hook and a front pin**, not two vertical pins - lowering something heavy blindly onto two pins
  is how it gets dropped.
- A tray that tilts out about its rear edge pinches in the MIDDLE, not at the back: put the tallest thing at the back.
- **Never design a printed part that needs mains wiring made off.** Use pre-made, keyed, latching connectors and
  short extensions to move a mating point where it's needed.
