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
then `/etc/sddm.conf`. The live ISO installs this package from the signed
`[lithos]` repository and retains only live-only `/etc/sddm.conf` and
`theme.conf.user` overlays.

## Brand assets

`background.png` is the Variant E (“Riven Crest”) Basalt wallpaper. `logo.png`
is the 256 px app icon shown in the login card (58 px, so the terracotta seam
applies). `logo-small.png` is the 32 px micro icon used in the top bar; it
omits terracotta to follow the brand rule against terracotta below 48 px.

## Source layout

All theme assets live directly in this package directory as regular files;
there are no package-local symlinks or duplicate copies under `iso/airootfs/`.
