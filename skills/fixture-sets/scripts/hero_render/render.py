#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["trimesh", "numpy", "networkx", "lxml", "scipy"]
# ///
"""A printed part - or a whole slicer plate - as a monument at dusk.

    render.py part.3mf out.png [--height-m 200] [--relief 0.9]
              [--res 2560x1440] [--samples 256] [--probe]

Takes STL, 3MF or PLY, exported STANDING the way it should stand. Nothing
about where it sits on the bed is assumed; it is measured:

  THE MAIN BODY is the largest. Its height becomes --height-m metres; any
  other bodies (legs, accessories) come along at the same scale.
  ITS FACE - with --relief D, the depth of an engraving on it - is found by
  that relief: the two densest planes across the body's thin axis, D apart,
  are the face and the engraved floors, and the floors GLOW. Which of the
  two is the face is told by which side has more sticking out behind it.
  The part is turned so the face looks at the camera. Without --relief the
  thin axis is just put across the view and nothing glows.

Then Blender renders it: black glass with a rippled, faintly iridescent
coat; a low sun found by sweeping rays along its elevation to the part's
edge, so the edge clips the disc into a starburst; haze that thins with
height; a few people for scale. Cycles on the GPU; --probe is 640x360 at 32
samples, seconds, for trying a look. Overrides from the environment: EXPO,
HAZE, GLOW, ORBIT, PEEK, SKY (see scene_blender.py).
"""
import argparse
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
import os
import shutil
BLENDER = os.environ.get("BLENDER") or shutil.which("blender") or \
    "/Applications/Blender.app/Contents/MacOS/Blender"


def measure(src, ply, relief=None):
    """Read the export, put the main face toward -y, write a PLY for Blender.
    Returns (face_y, floor_y, cx, cy, tall_mm) - the first two nan when
    there is no relief to find."""
    import numpy as np
    import trimesh
    s = trimesh.load(src)
    m = s.to_geometry() if isinstance(s, trimesh.Scene) else s
    bodies = sorted(m.split(only_watertight=False), key=lambda b: -b.volume)
    deck = bodies[0]
    lo, hi = deck.bounds
    thin = int(np.argmin(deck.extents[:2]))         # x or y on the bed
    if thin == 0:                                   # face across x: turn it
        rot = trimesh.transformations.rotation_matrix(np.pi / 2, [0, 0, 1])
        m.apply_transform(rot)
        deck.apply_transform(rot)
        lo, hi = deck.bounds

    def planes():
        v = deck.vertices[:, 1]
        TEXT_D = relief
        hist, edges = np.histogram(v, bins=int((hi[1] - lo[1]) / 0.05) + 1)
        mids = (edges[:-1] + edges[1:]) / 2
        top = mids[np.argsort(hist)[::-1][:12]]
        for a in top:                               # densest pair TEXT_D apart
            for b in top:
                if abs(abs(b - a) - TEXT_D) < 0.15:
                    return sorted((a, b))
        raise SystemExit(f"  no pair of dense planes {TEXT_D} apart - "
                         f"wrong --relief, or no engraving on this face")

    if relief is None:
        lo_all, hi_all = m.bounds
        m.export(ply)
        print(f"  {len(bodies)} bodies; the main one {deck.extents[0]:.1f} x "
              f"{deck.extents[1]:.1f} x {deck.extents[2]:.1f}, no relief")
        return (float("nan"), float("nan"), (lo_all[0] + hi_all[0]) / 2,
                (lo_all[1] + hi_all[1]) / 2, deck.extents[2])
    p0, p1 = planes()
    front, back = p0 - lo[1], hi[1] - p1            # how far each side sticks out
    if front > back:                                # the bosses are in front:
        rot = trimesh.transformations.rotation_matrix(np.pi, [0, 0, 1])
        m.apply_transform(rot)                      # so the face points +y -
        deck.apply_transform(rot)                   # turn it round
        lo, hi = deck.bounds
        p0, p1 = planes()
    face_y, floor_y = p0, p1                        # face toward -y
    lo_all, hi_all = m.bounds
    cx = (lo_all[0] + hi_all[0]) / 2
    cy = (lo_all[1] + hi_all[1]) / 2
    m.export(ply)
    print(f"  {len(bodies)} bodies; the main one {deck.extents[0]:.1f} x "
          f"{deck.extents[1]:.1f} x {deck.extents[2]:.1f}, face y {face_y:.2f}"
          f", floors {floor_y:.2f}")
    return face_y, floor_y, cx, cy, deck.extents[2]


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plate")
    ap.add_argument("out")
    ap.add_argument("--height-m", type=float, default=200.0)
    ap.add_argument("--relief", type=float, default=None,
                    help="depth of an engraving on the main face, mm")
    ap.add_argument("--res", default="2560x1440")
    ap.add_argument("--samples", type=int, default=256)
    ap.add_argument("--probe", action="store_true",
                    help="640x360 at 32 samples, a few seconds")
    a = ap.parse_args()
    w, h = (640, 360) if a.probe else map(int, a.res.split("x"))
    samples = 32 if a.probe else a.samples
    import tempfile
    ply = pathlib.Path(tempfile.gettempdir()) / "hero_render.ply"
    face_y, floor_y, cx, cy, tall = measure(a.plate, ply, a.relief)
    out = pathlib.Path(a.out).resolve()      # Blender cannot save relative
    r = subprocess.run([BLENDER, "-b", "-P", str(HERE / "scene_blender.py"),
                        "--", str(ply), str(out), str(w), str(h), str(samples),
                        f"{face_y:.3f}", f"{floor_y:.3f}", f"{cx:.3f}",
                        f"{cy:.3f}", f"{tall:.3f}", f"{a.height_m:g}"],
                       capture_output=True, text=True)
    for line in r.stdout.splitlines():
        if line.startswith("  ") or "Error" in line:
            print(line)
    if r.returncode != 0 or not out.is_file():
        print(r.stderr[-1500:])
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
