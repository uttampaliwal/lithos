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

The wallpaper and metadata sources in this package are package-local symlinks
to the canonical files under `iso/airootfs/usr/share/wallpapers/lithos/`.
`scripts/repo-build.sh` dereferences them while staging so clean-chroot builds
see regular files.
