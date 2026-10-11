#!/usr/bin/env python3
"""Run independent generator scripts at the same time.

    run_parallel.py gen_a.py gen_b.py sub/gen_c.py ...   [--jobs N]

Each script is run as its own process (so `uv run --script` shebangs work),
output captured. Reported in the order given, with each one's time, then
every failure's tail. Exit 1 if any failed.

SAFE WHEN each generator writes only its own outputs and reads none of the
others' - importing each other's CODE is fine, reading each other's freshly
written FILES is not. The slowest one becomes the whole wait; put a
regression alarm (a freeze check) in the same run if it, too, only reads
source.
"""
import argparse
import concurrent.futures
import os
import pathlib
import subprocess
import sys
import time


def run(path):
    t0 = time.time()
    r = subprocess.run([str(path)], capture_output=True, text=True,
                       cwd=path.parent)
    return path, r, time.time() - t0


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scripts", nargs="+")
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 4)
    a = ap.parse_args()
    paths = [pathlib.Path(s).resolve() for s in a.scripts]
    t0 = time.time()
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as ex:
        done = list(ex.map(run, paths))
    width = max(len(str(p.name)) for p in paths)
    for p, r, dt in done:
        print(f"  {p.name:{width}s}  {dt:6.1f} s"
              + ("" if r.returncode == 0 else "   FAILED"))
    print(f"  {len(done)} in {time.time() - t0:.1f} s")
    bad = [(p, r) for p, r, _ in done if r.returncode != 0]
    for p, r in bad:
        print(f"\n  --- {p.name} ---\n{r.stdout[-1500:]}{r.stderr[-1500:]}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
