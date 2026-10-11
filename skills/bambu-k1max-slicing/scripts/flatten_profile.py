#!/usr/bin/env python3
"""Flatten a BambuStudio profile's `inherits` chain into a standalone preset.

Why this exists
---------------
The bundled vendor profiles are thin. `Generic PLA @Creality.json` is barely
more than `{"inherits": "fdm_filament_pla"}`, and the real values live in
`fdm_filament_pla.json` -> `fdm_filament_common.json`.

When BambuStudio is handed such a file by *path* (`--load-filaments`), it does
not resolve `inherits`. Every inherited key silently falls back to the built-in
compiled defaults, which are not PLA:

    filament_max_volumetric_speed  2 mm^3/s   (real PLA: 12)
    filament_density               0 g/cm^3   (real PLA: 1.24)
    nozzle_temperature             200 C      (real PLA: 220)
    hot_plate_temp                 45 C       (real PLA: 60)

The volumetric cap is the dangerous one: it throttles *actual* flow regardless
of the speed settings. At a 0.42 x 0.2 mm extrusion (0.084 mm^2), 2 mm^3/s is
only ~24 mm/s, so a profile that claims 300 mm/s prints at a twelfth of that
and the estimate comes out ~4x too long. The zero density is the same bug
wearing a different hat - it is why `total_used_g` always read 0.0.

Resolving the chain ourselves fixes all of it at once.

Usage:
    flatten_profile.py <profile.json> <out.json> [--set key=value ...]
"""
from __future__ import annotations

import json
import pathlib
import sys

MAX_DEPTH = 16


def load_chain(path):
    """Return profiles from the root ancestor down to `path`.

    `inherits` names a sibling file in the same vendor directory (without the
    .json suffix)."""
    path = pathlib.Path(path).resolve()
    chain, seen = [], set()
    cur = path
    for _ in range(MAX_DEPTH):
        if cur in seen:
            raise ValueError(f"circular inherits at {cur}")
        seen.add(cur)
        data = json.loads(cur.read_text())
        chain.append((cur, data))
        parent = data.get("inherits")
        if not parent:
            break
        nxt = cur.parent / f"{parent}.json"
        if not nxt.is_file():
            print(f"warn: cannot resolve inherits {parent!r} from {cur.name}",
                  file=sys.stderr)
            break
        cur = nxt
    else:
        raise ValueError(f"inherits chain deeper than {MAX_DEPTH}")
    chain.reverse()
    return chain


def flatten(path, overrides=None):
    chain = load_chain(path)
    out = {}
    for _src, data in chain:
        out.update(data)
    leaf = chain[-1][1]
    # identity must stay the leaf's, not an ancestor's
    for k in ("name", "from", "instantiation", "setting_id", "filament_id"):
        if k in leaf:
            out[k] = leaf[k]
        else:
            out.pop(k, None)
    # `inherits` is left in place: every inherited key is now literal in this
    # file and a child key beats a parent one, so keeping it cannot change the
    # result - but removing it risks tripping BambuStudio's preset validation.
    out.update(overrides or {})
    return out, [p.name for p, _ in chain]


def main():
    args = sys.argv[1:]
    if len(args) < 2:
        sys.exit(__doc__)
    src, dst = args[0], args[1]
    overrides = {}
    i = 2
    while i < len(args):
        if args[i] == "--set":
            k, _, v = args[i + 1].partition("=")
            overrides[k] = v
            i += 2
        else:
            sys.exit(f"unknown arg: {args[i]}")
    data, names = flatten(src, overrides)
    pathlib.Path(dst).write_text(json.dumps(data, indent=2))
    print(f"flattened {' <- '.join(reversed(names))} -> {len(data)} keys",
          file=sys.stderr)


if __name__ == "__main__":
    main()
