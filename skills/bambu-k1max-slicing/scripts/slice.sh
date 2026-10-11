#!/usr/bin/env bash
# Slice an STL to Creality K1 Max G-code using the BambuStudio CLI.
#
# Usage:
#   scripts/slice.sh <input.stl> [--nozzle 0.4|0.6|0.8] [--quality NAME] \
#                    [--filament NAME] [--outdir DIR]
#
# Examples:
#   scripts/slice.sh tmp/plate_20x20.stl
#   scripts/slice.sh tmp/bracket.stl --nozzle 0.4 --quality "0.20mm Standard"
#
# Notes:
#  * BambuStudio reads STL units as MILLIMETRES. Model in mm (1 unit = 1 mm).
#  * outputdir MUST be absolute or BambuStudio silently fails to create it.
#  * Output G-code is named "<plate>_1.gcode" by the slicer.
set -euo pipefail

BS="/Applications/BambuStudio.app/Contents/MacOS/BambuStudio"
PROF="/Applications/BambuStudio.app/Contents/Resources/profiles/Creality"

nozzle="0.4"
quality="0.20mm Standard"
filament="Generic PLA @Creality"
outdir=""
support=0
brim=""   # empty = off; otherwise brim width in mm

input="${1:?usage: slice.sh <input.stl> [options]}"; shift || true
while [[ $# -gt 0 ]]; do
  case "$1" in
    --nozzle)   nozzle="$2"; shift 2 ;;
    --quality)  quality="$2"; shift 2 ;;
    --filament) filament="$2"; shift 2 ;;
    --outdir)   outdir="$2"; shift 2 ;;
    --support)  support=1; shift ;;
    --brim)     # optional numeric width follows; default 5 mm
                if [[ "${2:-}" =~ ^[0-9]+(\.[0-9]+)?$ ]]; then brim="$2"; shift 2
                else brim="5"; shift; fi ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done

# Resolve absolute paths.
input="$(cd "$(dirname "$input")" && pwd)/$(basename "$input")"
[[ -z "$outdir" ]] && outdir="$(dirname "$input")"
mkdir -p "$outdir"
outdir="$(cd "$outdir" && pwd)"

machine="$PROF/machine/Creality K1 Max ${nozzle} nozzle.json"
# Process profiles use "K1Max" (no space) e.g. "0.20mm Standard @Creality K1Max 0.4 nozzle"
process="$PROF/process/${quality} @Creality K1Max ${nozzle} nozzle.json"
fil="$PROF/filament/${filament}.json"

for f in "$machine" "$process" "$fil"; do
  [[ -f "$f" ]] || { echo "missing profile: $f" >&2; exit 1; }
done

SCRIPTDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FLATTEN="$SCRIPTDIR/flatten_profile.py"

# The bundled vendor profiles are stubs that defer to an `inherits` parent, and
# BambuStudio does NOT resolve that chain for a profile passed by path - it
# quietly substitutes compiled-in defaults instead. For filament that means a
# 2 mm^3/s volumetric cap and density 0, which throttles the real print speed
# to ~24 mm/s and inflates the time estimate ~4x. Flatten every profile first.
tmpdir="$(mktemp -d -t k1max_prof)"
trap 'rm -rf "$tmpdir"' EXIT

python3 "$FLATTEN" "$machine" "$tmpdir/machine.json"
python3 "$FLATTEN" "$fil" "$tmpdir/filament.json"

procsets=()
if [[ "$support" == "1" ]]; then
  procsets+=(--set "enable_support=1" --set "support_type=tree(auto)"
             --set "support_threshold_angle=45")
fi
if [[ -n "$brim" ]]; then
  procsets+=(--set "brim_type=outer_only" --set "brim_width=$brim")
fi
# bash 3.2 (macOS) treats an empty array as unbound under `set -u`
python3 "$FLATTEN" "$process" "$tmpdir/process.json" ${procsets[@]+"${procsets[@]}"}

machine="$tmpdir/machine.json"
process="$tmpdir/process.json"
fil="$tmpdir/filament.json"
settings="$machine;$process"

note=""
[[ "$support" == "1" ]] && note+=" +tree-supports"
[[ -n "$brim" ]] && note+=" +brim${brim}mm"

# surfaced in the banner because a value of 2 means the flatten did not take
# and the whole slice will be ~4x too slow (see SKILL.md)
flow="$(python3 -c "
import json
v = json.load(open('$fil')).get('filament_max_volumetric_speed', '?')
print(v[0] if isinstance(v, list) else v)")"
note+=" (flow ${flow} mm3/s)"

echo ">> slicing $(basename "$input") for K1 Max (${nozzle} nozzle, ${quality}${note})"
"$BS" \
  --load-settings "$settings" \
  --load-filaments "$fil" \
  --slice 0 --outputdir "$outdir" "$input" \
  2>&1 | grep -viE "trace|StaticPrintConfig" || true

result="$outdir/result.json"
if [[ -f "$result" ]] && grep -q '"return_code": 0' "$result"; then
  gcode="$(ls -t "$outdir"/*.gcode 2>/dev/null | head -1)"
  echo ">> OK gcode: $gcode"
else
  echo ">> SLICE FAILED (see $result)" >&2
  exit 1
fi
