#!/usr/bin/env bash
# Copy a G-code file onto a mounted USB stick for the Creality K1 Max.
#
# Usage:
#   scripts/usb_copy.sh <file.gcode> [VOLUME_NAME]
#
# With no VOLUME_NAME it lists removable volumes under /Volumes and, if exactly
# one non-system volume is present, uses it. macOS mounts USB sticks at
# /Volumes/<label>. The K1 Max reads .gcode from the USB root.
set -euo pipefail

src="${1:?usage: usb_copy.sh <file.gcode> [VOLUME_NAME]}"
[[ -f "$src" ]] || { echo "no such file: $src" >&2; exit 1; }
vol="${2:-}"

# System entries we never treat as a USB target.
is_system() { [[ "$1" == "Macintosh HD" || "$1" == ".timemachine" ]]; }

if [[ -z "$vol" ]]; then
  mapfile -t cand < <(for d in /Volumes/*; do
    n="$(basename "$d")"; is_system "$n" || [[ -L "$d" ]] || echo "$n"; done)
  if [[ ${#cand[@]} -eq 0 ]]; then
    echo "no USB volume found under /Volumes. Insert the stick and retry." >&2; exit 1
  elif [[ ${#cand[@]} -gt 1 ]]; then
    echo "multiple volumes found; pass one explicitly:" >&2
    printf '  %s\n' "${cand[@]}" >&2; exit 1
  fi
  vol="${cand[0]}"
fi

dest="/Volumes/$vol"
[[ -d "$dest" ]] || { echo "volume not mounted: $dest" >&2; exit 1; }

echo ">> copying $(basename "$src") -> $dest/"
cp "$src" "$dest/"
sync
echo ">> done. Eject with: diskutil eject \"$dest\""
