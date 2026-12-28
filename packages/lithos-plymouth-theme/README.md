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
initramfs. The `lithos-hooks` package also ships a guarded pacman hook at
`80-lithos-plymouth-theme.hook` that selects the `lithos` theme on
install/upgrade when no different explicit user theme is configured. It only
writes the theme selection and does not rebuild the initramfs itself.

Instead, this package installs a trigger-only mkinitcpio install hook at
`/usr/lib/initcpio/install/lithos-plymouth-theme`. That file matches
mkinitcpio's `90-mkinitcpio-install.hook` path trigger (`usr/lib/initcpio/*`),
so the upstream hook rebuilds the initramfs exactly once, after the priority-80
theme-selection hook has run, on every install or upgrade of this package. This
avoids duplicate initramfs rebuilds in transactions that also install or
upgrade `plymouth` or a kernel. Its `build()` and `help()` functions are
intentionally inert if mkinitcpio inspects the file; never add
`lithos-plymouth-theme` to `HOOKS=`.

The live ISO installs this package from the signed `[lithos]` repository and
keeps only its live-only `/etc/plymouth/plymouthd.conf` selection overlay
(`customize_airootfs.sh` restores that selection after package installation
and rebuilds the initramfs).

## Source layout

All theme assets and the trigger-only mkinitcpio install file live directly in
this package directory as regular files; there are no package-local symlinks
or duplicate copies under `iso/airootfs/`.
