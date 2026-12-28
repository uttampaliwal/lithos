# lithos-branding

Installs Lithos identity assets without conflicting with Arch base packages:

- `/usr/share/lithos/os-release` — canonical Lithos `os-release` content
- `/usr/share/lithos/branding.json` — machine-readable branding metadata
- `/usr/share/lithos/branding/` — Variant E (“Riven Crest”) SVG masters
- `/usr/share/icons/hicolor/` — `lithos` application icons (scalable SVG and
  16/24/32/256 px PNGs)
- `/usr/share/wallpapers/lithos/` — Lithos Plasma wallpaper and metadata
- `/usr/share/libalpm/hooks/lithos-os-release.hook` and
  `/usr/share/libalpm/scripts/lithos-os-release` — atomically update
  `/usr/lib/os-release` after `filesystem` or `lithos-branding` is installed
  or upgraded

The package intentionally does **not** own `/usr/lib/os-release` or
`/etc/os-release`; both are managed by `filesystem` (with `/etc/os-release`
symlinked to `../usr/lib/os-release`).

## Brand identity — Variant E (“Riven Crest”)

### Palette

| Token | Hex | Role |
|-------|-----|------|
| Basalt | `#1B2733` | Dark surfaces and primary background |
| Limestone | `#F6F0E4` | Primary ink and light surfaces |
| Terracotta | `#C65A32` | Accent seam and highlights |
| Slate / Ash | `#5F6A73` | Muted neutral |
| Slate Light | `#A7B0B7` | Secondary text on Basalt |

### Fonts and artwork rules

- Wordmark: Fraunces SemiBold (`opsz=144`, `wght=600`, `SOFT=0`, `WONK=0`),
  tracking `-0.02em`.
- Subtitle (`ARCH-BASED LINUX`): Inter Medium, uppercase, tracking `0.15em`.
- All lettering is outlined to paths. The SVGs contain no `<text>` elements and
  require no runtime fonts.

### File usage

| Files | Use |
|-------|-----|
| `lithos-symbol.svg`, `lithos-symbol-light.svg` | Full-colour three-slab symbol with terracotta seam for light/dark surfaces (colour versions merge the middle/bottom slabs and overlay the terracotta band) |
| `lithos-symbol-mono.svg` | Single-ink `currentColor` symbol with three slabs and two negative cuts |
| `lithos-symbol-micro.svg` (canonical 32 px), `lithos-symbol-micro-{16,24,32}.svg` | Pixel-snapped integer-grid micro marks derived from the symbol |
| `lithos-wordmark.svg` | Standalone outlined wordmark, `currentColor` |
| `lithos-primary-{light,dark}.svg` | Vertical symbol + wordmark + subtitle lockup for light/dark surfaces |
| `lithos-horizontal-{light,dark}.svg` | Horizontal lockup with subtitle |
| `lithos-horizontal-compact-{light,dark}.svg` | Compact horizontal lockup without subtitle |
| `lithos-icon.svg` | 256 px rounded Basalt app icon tile |
| `lithos-icon-{16,24,32}.svg` | Pixel-snapped small app icons without terracotta |

**No terracotta below 48 px.** For any mark rendered shorter than 48 px, omit
the terracotta seam and use the mono/micro symbol or the 16/24/32 px app icons
(which already omit it). The full symbol and 256 px icon are only for renders
at or above 48 px.

All source files live directly in this package directory as regular files.
`iso/airootfs/` no longer carries shared branding or wallpaper copies; the
installed `lithos-branding` package is the single source of truth. On the live
ISO, `mkarchiso` appends `IMAGE_ID` and `IMAGE_VERSION` to
`/usr/lib/os-release` before running `customize_airootfs.sh`, which seeds the
package's `/usr/share/lithos/os-release` and preserves those live-only image
metadata lines.
