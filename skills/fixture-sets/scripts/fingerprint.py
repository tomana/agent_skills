#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["trimesh", "numpy"]
# ///
"""Fingerprint every generated mesh, so a refactor can prove it changed nothing.

    fingerprint.py save    before.json [--root DIR] [--glob '**/*.stl']
    fingerprint.py compare before.json [--root DIR] [--glob '**/*.stl']

Per file: volume, area, bounds, vertex and face counts, and a hash of the
vertex set rounded to 0.001 and sorted - so the same geometry written in a
different order still matches, and a real change anywhere does not.

PROVE THE BUILD IS DETERMINISTIC FIRST: build, save, build again, compare.
If that shows changes, the fingerprint cannot tell your change from noise.
"""
import argparse
import hashlib
import json
import pathlib
import sys

import numpy as np
import trimesh


def prints(root, pattern):
    out = {}
    for f in sorted(pathlib.Path(root).glob(pattern)):
        m = trimesh.load(f, force="mesh")
        v = np.round(m.vertices, 3)
        v = v[np.lexsort(v.T[::-1])]
        out[str(f.relative_to(root))] = dict(
            vol=round(float(m.volume), 2), area=round(float(m.area), 2),
            bounds=np.round(m.bounds, 3).tolist(),
            nv=len(m.vertices), nf=len(m.faces),
            h=hashlib.sha1(v.tobytes()).hexdigest()[:16])
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=("save", "compare"))
    ap.add_argument("file")
    ap.add_argument("--root", default=".")
    ap.add_argument("--glob", default="**/*.stl")
    a = ap.parse_args()
    now = prints(a.root, a.glob)
    if a.mode == "save":
        pathlib.Path(a.file).write_text(json.dumps(now, indent=1))
        print(f"  saved {len(now)} fingerprints")
        return 0
    old = json.loads(pathlib.Path(a.file).read_text())
    bad = 0
    for k in sorted(set(old) | set(now)):
        x, y = old.get(k), now.get(k)
        if x == y:
            continue
        bad += 1
        if x is None or y is None:
            print(f"  {'NEW' if x is None else 'GONE'} {k}")
            continue
        fields = [f for f in x if x[f] != y.get(f)]
        print(f"  CHANGED {k}: " + ", ".join(
            f"{f} {x[f]} -> {y[f]}" for f in fields if f != "h")
            + ("  (vertex hash)" if "h" in fields else ""))
    print(f"  {len(now)} meshes, {bad} changed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
