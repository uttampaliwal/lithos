# lithos-plymouth-theme

Installs the Lithos Plymouth boot splash theme under
`/usr/share/plymouth/themes/lithos/`.

## Activation

This package intentionally does **not** own `/etc/plymouth/plymouthd.conf`
(that file belongs to the `plymouth` package). Plymouth 26.134.x reads only
`/etc/plymouth/plymouthd.conf`; it does not support a `conf.d` drop-in
directory.

On an installed system, activate the theme with:

```bash
sudo plymouth-set-default-theme -R lithos
```

That updates `Theme=lithos` in `/etc/plymouth/plymouthd.conf` and rebuilds the
initramfs. The `lithos-hooks` package also ships a guarded pacman hook that
selects the `lithos` theme on install/upgrade when no different explicit user
theme is configured, and rebuilds the initramfs with
`plymouth-set-default-theme -R lithos` only when `mkinitcpio` and presets are
present. The live ISO keeps its own `/etc/plymouth/plymouthd.conf` overlay
until Phase 1C switches the ISO to install this package from `[lithos]`.

## Source layout

Theme assets in this package are package-local symlinks to the canonical files
under `iso/airootfs/usr/share/plymouth/themes/lithos/`. `scripts/repo-build.sh`
dereferences them while staging so clean-chroot builds see regular files.
