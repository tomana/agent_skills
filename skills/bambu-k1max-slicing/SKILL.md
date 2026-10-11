---
name: bambu-k1max-slicing
description: Slice an STL into Creality K1 Max G-code with the BambuStudio command-line slicer, then copy the G-code onto a USB stick to print. Use when turning a modelled STL into a printable .gcode for the K1 Max, or loading G-code onto a thumbdrive. To create the STL in the first place, see the blender-fixtures skill.
compatibility: macOS with BambuStudio 2.x at /Applications/BambuStudio.app. Uses the bundled Creality K1 Max system profiles — no extra downloads.
---

# Bambu K1 Max slicing

Selecting "Creality K1 Max" in the BambuStudio GUI only chooses a **machine
profile**. The CLI does the identical thing by loading that profile file, so no
GUI is needed — the emitted G-code carries `printer_model = Creality K1 Max`
and `gcode_flavor = klipper`, with a `START_PRINT EXTRUDER_TEMP=.. BED_TEMP=..`
header the K1 Max firmware expects.

## Slicing

Use [`scripts/slice.sh`](scripts/slice.sh):

```bash
skills/bambu-k1max-slicing/scripts/slice.sh tmp/plate_20x20.stl
# options:
#   --nozzle   0.4 | 0.6 | 0.8         (default 0.4)
#   --quality  "0.20mm Standard"       (a process-profile prefix, default this)
#   --filament "Generic PLA @Creality" (default this)
#   --outdir   DIR                     (default: alongside the STL)
#   --support                          (auto tree supports; off by default)
#   --brim [WIDTH]                     (outer brim, default 5 mm; off by default)
```

It writes `<plate>_1.gcode` next to the STL (the slicer names it, not us) and
prints the path. On success `result.json` contains `"return_code": 0`.

Three CLI facts the script encodes so you don't have to rediscover them:

- **STL is millimetres.** A part exported in metres slices to nothing ("No
  layers were detected"). The blender-fixtures skill models in mm for this
  reason.
- **`--outputdir` must be absolute.** With a relative path BambuStudio warns
  *"the parent path … is not there"* and silently produces no G-code. The
  script resolves paths to absolute before calling.
- **Profile names differ by type.** The *machine* profile is spelled
  `Creality K1 Max 0.4 nozzle`, but the matching *process* profile uses
  `... @Creality K1Max 0.4 nozzle` — "K1Max", no space. The script builds both.
- **Profiles must be flattened first** — see below. This one is a trap.

Available process (quality) prefixes for the 0.4 nozzle include
`0.20mm Standard`, `0.16mm Optimal`, `0.24mm Draft`; the 0.6/0.8 nozzles have
their own (`0.30mm Standard`, `0.40mm Standard`). Bundled profiles live under
`/Applications/BambuStudio.app/Contents/Resources/profiles/Creality/`.

## Do I need supports? (headless check)

Use [`scripts/check_supports.sh`](scripts/check_supports.sh) — it slices the
part once with auto tree-supports into a scratch dir and reports a verdict:

```bash
skills/bambu-k1max-slicing/scripts/check_supports.sh part.stl
# NEEDS SUPPORT / OVERHANGS / CLEAN, plus the slice.sh flags to use next
```

How it decides, by reading `feature_type_times` in the slicer's `result.json`:
a non-zero **`Support`** key means the slicer actually laid support down, so
the part needs it; an **`Overhang wall`** key means overhang perimeters exist
(steep but often printable); neither means it prints clean flat. A part that
needs support slices best with `--support --brim`. Reorienting the part
face-down first (blender-fixtures `orient_face_down`) often removes the need
for support entirely.

Don't trust `warning_message` for this. `--support` injects
`enable_support/support_type=tree(auto)` into a flattened copy of the process
preset; it does not modify the bundled profile.

## `inherits` is not resolved — always flatten (the 4x slowdown trap)

The bundled vendor profiles are **stubs**. `Generic PLA @Creality.json` is
little more than `{"inherits": "fdm_filament_pla"}`, with the actual values two
levels up in `fdm_filament_pla.json` → `fdm_filament_common.json`. The machine
and process profiles are layered the same way.

When BambuStudio is given a profile by **path** (`--load-settings`,
`--load-filaments`), it does **not** walk that chain. Every inherited key
silently falls back to the compiled-in defaults, which are not PLA and not this
printer:

| key | unflattened default | real value |
|---|---|---|
| `filament_max_volumetric_speed` | **2 mm³/s** | 12 mm³/s |
| `filament_density` | 0 | 1.24 |
| `nozzle_temperature` | 200 °C | 220 °C |
| `hot_plate_temp` | 45 °C | 60 °C |
| `travel_acceleration` | 500 | 700 |

The volumetric cap is the damaging one. It throttles **actual flow** no matter
what the speed settings say: at a 0.42 × 0.2 mm extrusion (0.084 mm²), 2 mm³/s
is only ~24 mm/s, so a profile advertising 300 mm/s prints at a twelfth of it.
A plate that really takes **2 h 30 m sliced correctly estimated 9 h 24 m**
unflattened — and nothing in the output says the profile was ignored. Density 0
is the same bug wearing a different hat: it is why `total_used_g` used to read
0.0, and the low 45 °C bed temp likewise came from the default, not from PLA.

[`scripts/flatten_profile.py`](scripts/flatten_profile.py) resolves the chain
(parent first, child wins) and `slice.sh` now runs it on all three profiles
automatically, so this is handled. It is worth knowing because:

- **Any print-time estimate from before this fix is roughly 4x too long.** Do
  not redesign geometry to chase a slow estimate without checking flow first.
- `slice.sh` prints the resolved flow rate in its banner —
  `(flow 12 mm3/s)`. If that reads `2`, the flattening did not take.
- Use it directly for one-off overrides:
  `flatten_profile.py <in.json> <out.json> --set key=value`

## Sanity-checking an estimate

```bash
grep -a -m1 "estimated printing time" tmp/plate_1.gcode
```

The G-code header is the number the printer will actually show. It agrees with
`sum(result.json → feature_type_times)`, so either is fine — but both are only
as good as the flow cap above.

To compare against a slice the user made in the GUI, read the settings straight
out of their saved 3MF and diff **every** key, not a hand-picked few:

```python
import zipfile, json
json.loads(zipfile.ZipFile("project.3mf").read("Metadata/project_settings.config"))
```

versus the `; key = value` block at the end of your own G-code. A Bambu Studio
project 3MF can also be re-sliced directly by `slice.sh`, and it carries its
own settings, which makes it a good reference point.

## Loading onto the USB stick

Use [`scripts/usb_copy.sh`](scripts/usb_copy.sh):

```bash
skills/bambu-k1max-slicing/scripts/usb_copy.sh tmp/plate_1.gcode USBSTICK
```

macOS mounts USB sticks at `/Volumes/<label>`; the K1 Max reads `.gcode` from
the stick's root. With no volume name the script auto-selects a single
removable volume and refuses if there is more than one, so pass the label
explicitly when other volumes (disk images, network shares) are mounted.

**This has side effects — confirm with the user first.** It writes to removable
media and the resulting print occupies the printer. Always eject before
telling the user to unplug, or the copy may not be flushed:

```bash
diskutil eject /Volumes/USBSTICK
```

Identify which volume is the real USB stick with
`diskutil info /Volumes/<name>` — look for `Protocol: USB` (a `Disk Image`
protocol is a mounted `.dmg`, not a thumbdrive).
