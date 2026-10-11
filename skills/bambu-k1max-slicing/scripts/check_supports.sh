#!/usr/bin/env bash
# Decide whether an STL needs support on the K1 Max — headlessly.
#
# It slices the part once with auto tree-supports enabled and reads what the
# slicer actually did:
#   * a non-zero "Support" entry in feature_type_times  => the slicer laid
#     support down, so the part genuinely needs it.
#   * an "Overhang wall" entry                          => there are overhang
#     perimeters (steep but maybe printable) worth a look.
#   * neither                                           => prints clean flat.
#
# Usage:
#   scripts/check_supports.sh <input.stl> [--nozzle 0.4] [--quality NAME]
#
# Prints a verdict line starting with one of: NEEDS SUPPORT / OVERHANGS / CLEAN
# and exits 0 (needs/overhangs) or 0 (clean) — the verdict is in the text, not
# the exit code, so callers can slice accordingly.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
input="${1:?usage: check_supports.sh <input.stl> [slice.sh options]}"; shift || true

# Slice once with supports on into a scratch dir so we never clobber a real
# print's result.json.
scratch="$(mktemp -d -t k1max_support)"
trap 'rm -rf "$scratch"' EXIT

"$here/slice.sh" "$input" --support --outdir "$scratch" "$@" >/dev/null 2>&1 || {
  echo "SLICE FAILED — could not evaluate supports (see the model for manifold errors)" >&2
  exit 2
}

python3 - "$scratch/result.json" "$(basename "$input")" <<'PY'
import json, sys
result, name = sys.argv[1], sys.argv[2]
t = json.load(open(result))["sliced_plates"][0].get("feature_type_times", {})
support = float(t.get("Support", 0) or 0)
iface   = float(t.get("Support interface", 0) or 0)
overh   = float(t.get("Overhang wall", 0) or 0)

if support > 0:
    print(f"NEEDS SUPPORT  {name}: slicer laid {support:.0f}s of support"
          f"{f' (+{iface:.0f}s interface)' if iface else ''}.")
    print("  -> slice with:  slice.sh <stl> --support --brim")
    print("     tree(auto) supports are already what --support enables; the brim"
          " helps the thin support/first layer stick.")
elif overh > 0:
    print(f"OVERHANGS       {name}: no support needed, but {overh:.0f}s of overhang"
          " perimeters exist.")
    print("  -> usually prints fine as-is; if a face sags, either add --support"
          " or reorient the part face-down first (blender-fixtures orient_face_down).")
else:
    print(f"CLEAN           {name}: no support, no overhang walls — prints flat.")
    print("  -> slice with:  slice.sh <stl>   (add --brim only for tall/narrow parts)")
PY
