# Gotchas (each one cost an iteration)

## Geometry

- **Holes in a 2D polygon before `extrude_polygon` can crack the triangulation** - a thin ring around a hole comes
  out broken or non-manifold. Extrude the solid outline, then cut the holes as 3D cylinders.
- **Coplanar unions** (two solids sharing a face exactly) give slivers and non-manifold edges. Overlap 0.3-0.5 mm.
- **Cut order matters near features**: a cut ~1 mm from another feature can snap vertices; make the delicate cut
  last.
- A clearance **buffer can detach a tab** (the neck got eaten): extend the neck 1 mm back into the body.
- After booleans: `merge_vertices()` + `trimesh.repair.fix_normals()`; then check `is_watertight` and body count.
- When a boolean leaves a floating fragment (a lip over a pocket), keep the largest body - and find the cause.
- 2D cross product in numpy on (N, 2) arrays is deprecated: write `a[:,0]*b[:,1] - a[:,1]*b[:,0]`.

## Booleans: manifold3d lies, three ways

Each cost hours and each was found by a check, not by eye.

1. **A difference can make a solid BIGGER.** A shank and its countersink cut in one `diff()` on a non-z axis grew
   the part by ~1000 mm3. Use `cad.screw_hole()` (one revolved cutter, no crossing circle).
2. **A batched difference silently skips cutters.** Six of eight holes came out solid from identical code with
   watertight, well-placed cutters. **One cutter, one call.**
3. **An intersection invents volume on coplanar faces.** A lap lying flat on a wall with a bolt hole through it
   reported 543 mm3 of the neighbour as overlap; 0.01 mm off the plane it was 0.2. Use `cad.real_overlap()`, which
   keeps only bodies whose INTERIOR samples (`volume_mesh`, not `sample`, which returns surface points) lie in both.

More of the same family:

- **Subtract a half off, never intersect it on.** `inter(part, box)` to cut a part in two came back as twelve
  bodies, eleven of them empty slivers, and the next boolean turned the slivers into 9000 mm3 of phantom material.
  `diff(part, box_of_the_other_half)` gave one body.
- **When a union seems to add far too much, suspect the OPERAND**: if the first union adds thousands and every later
  one adds the right few, the mesh it started from is defective.
- **A boolean can add material far from the cut** (a cutter ending inside a wall). Where a feature can be BUILT IN
  rather than cut, build it in.
- **A straight hole into a drafted wall leaves zero-volume shells.** Drop shells with no volume; keep anything with
  real volume so a genuine break still shows.
- **Merging two solids that meet on a plane**: the bridging material must cover the whole shared plane and nothing
  else - take it as `blank ∩ a band straddling the seam` rather than clipping by hand. Then TRY its thickness: 0.5
  and 2.0 came out watertight, 1.0 did not (a float32 coincidence, found only by trying three).
- **A countersink cone in the same phase as its N-gon shank** crosses it on N vertex pairs microns apart: fine in
  float64, merged non-manifold in a float32 STL. Rotate half a step (`cad.csink`) or use `cad.screw_hole`.
- **Point contacts become non-manifold vertices in float32.** Offset features 0.5 mm so they overlap.
- **A union across a plane two solids only TOUCH leaves the plane in the mesh** - invisible in every number,
  visible in a render as a line. Overlap, don't abut.

## Voxels and imports

- `VoxelGrid.marching_cubes` returns the mesh in voxel INDEX space: `apply_transform(grid.transform)`. `fill()`
  MUTATES the grid it is called on.
- STEP -> glTF (cascadio) is in METRES: scale x1000. CAD part names sit on ancestor nodes.

## Libraries

- `mesh.section()` needs **scipy**; `mesh.contains()` needs **rtree**; `polygons_full` pulls rtree too. Missing
  ones fail only when that call runs - put them in the script's dependency block.
- 3mf export needs **lxml** and **networkx**.
- `trimesh.load()` of a 3mf returns a Scene: `scene.dump()` gives the placed meshes.

## Pictures

- Cropping a render by its alpha: **clamp the start index at 0** (`max(0, ys.min() - pad)`). A part touching the
  frame edge gives a negative start, numpy wraps it, and the crop is empty ("zero-size array").
- Blender's default camera clip end culls a scene in millimetres ~1 m away: set `clip_end` high.
- Section plots: combine the loops with symmetric difference, or holes come out filled.

## Process

- **An image viewer may cache by path**: a regenerated PNG can show the old picture - write it under a new name. macOS
  Quick Look caches STL previews by file: `qlmanage -r cache`.
- **`str.replace` fails silently** in an edit script: `assert old in s` first, and `py_compile` every touched file.
- Look before `git add -A`: raw vendor files, photos and drawings must not ride along.
- Profile with a WARM environment: a fresh `uv` environment's first import can take ~50 s and drowns everything.
- A bed layout that "looks" fine can be 6 mm too wide: print the plate bounds on every run.
- Paths and names: say exactly which files to print; a stale 3mf from an older run looks just like the new one.
