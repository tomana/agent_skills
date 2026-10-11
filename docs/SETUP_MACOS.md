
# macOS permissions setup

This repo drives two downloaded GUI apps from the command line:
`/Applications/Blender.app` and `/Applications/BambuStudio.app`. Because both
were downloaded (not installed from the App Store), macOS tags them with the
`com.apple.quarantine` extended attribute, and Gatekeeper can refuse to launch
them until it is cleared.

## Clearing quarantine

Symptom: the app refuses to open, or double-clicking shows *"cannot be opened
because the developer cannot be verified."* Fix, per app:

```bash
sudo xattr -dr com.apple.quarantine /Applications/Blender.app
sudo xattr -dr com.apple.quarantine /Applications/BambuStudio.app
```

Notes learned in practice:

- **Headless use is unaffected.** `Blender --background --python …` and the
  `BambuStudio` CLI slicer both run even while the bundle is still quarantined —
  quarantine only gates the *GUI* launch via Gatekeeper. So the modelling and
  slicing pipelines work without this step; clear it only if you also want to
  open the apps by hand.
- **`sudo` is required.** Without it, `xattr -dr` on files inside
  `/Applications/*.app` returns `Operation not permitted`. The CLI agent cannot
  supply a sudo password, so a human runs these two commands once.
- Verify with `xattr /Applications/Blender.app` — a top-level entry without
  `com.apple.quarantine` is enough for Gatekeeper to allow launch, even if a
  recursive scan still lists internal signed resources.

## USB volumes

macOS auto-mounts a USB stick at `/Volumes/<label>` with the user's normal
permissions — no elevation needed to copy files. The only gotcha is telling a
real thumbdrive apart from other mounted volumes: `diskutil info /Volumes/<name>`
and look for `Protocol: USB` (a `Disk Image` protocol is a mounted `.dmg`).
Always `diskutil eject /Volumes/<label>` before unplugging so writes are
flushed. This is covered operationally in the bambu-k1max-slicing skill.
