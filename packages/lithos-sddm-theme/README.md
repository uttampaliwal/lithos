# lithos-sddm-theme

Installs the Qt6 SDDM login theme under `/usr/share/sddm/themes/lithos/`.

## Live-credential hint gating

`theme.conf` sets `showLiveHint=false` by default, so installed systems never
show the live ISO login credentials. `Main.qml` reads `config` defensively
(SDDM exposes `theme.conf` as a QVariantMap of INI strings; property access is
used, not nonexistent `boolValue()`/`stringValue()` methods).

The live ISO overlay supplies `/usr/share/sddm/themes/lithos/theme.conf.user`
with `showLiveHint=true` and the live subtitle. SDDM loads `theme.conf.user`
after `theme.conf`; that file is live-only and must never ship in this package
or on installed systems.

## Activation

This package intentionally does **not** own `/etc/sddm.conf` or
`/etc/sddm.conf.d/`. On an installed system, select the theme with an SDDM
drop-in (for example `/etc/sddm.conf.d/10-lithos-theme.conf`):

```ini
[Theme]
Current=lithos
```

SDDM reads `/usr/lib/sddm/sddm.conf.d/*.conf`, then `/etc/sddm.conf.d/*.conf`,
then `/etc/sddm.conf`. The live ISO keeps its own `/etc/sddm.conf` overlay
until Phase 1C switches the ISO to install this package from `[lithos]`.

## Source layout

Theme assets in this package are package-local symlinks to the canonical files
under `iso/airootfs/usr/share/sddm/themes/lithos/`. `scripts/repo-build.sh`
dereferences them while staging so clean-chroot builds see regular files.
