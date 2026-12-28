# lithos-branding

Installs Lithos identity assets without conflicting with Arch base packages:

- `/usr/share/lithos/os-release` — canonical Lithos `os-release` content
- `/usr/share/lithos/branding.json` — machine-readable branding metadata
- `/usr/share/wallpapers/lithos/` — Lithos Plasma wallpaper and metadata
- `/usr/share/libalpm/hooks/lithos-os-release.hook` and
  `/usr/share/libalpm/scripts/lithos-os-release` — atomically update
  `/usr/lib/os-release` after `filesystem` or `lithos-branding` is installed
  or upgraded

The package intentionally does **not** own `/usr/lib/os-release` or
`/etc/os-release`; both are managed by `filesystem` (with `/etc/os-release`
symlinked to `../usr/lib/os-release`).

All source files live directly in this package directory as regular files.
`iso/airootfs/` no longer carries shared branding or wallpaper copies; the
installed `lithos-branding` package is the single source of truth. On the live
ISO, `mkarchiso` appends `IMAGE_ID` and `IMAGE_VERSION` to
`/usr/lib/os-release` before running `customize_airootfs.sh`, which seeds the
package's `/usr/share/lithos/os-release` and preserves those live-only image
metadata lines.
