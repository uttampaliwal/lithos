# lithos-desktop-kde

Meta-package for the Lithos KDE Plasma 6 desktop and its Look-and-Feel theme.

## Contents

- `/usr/share/plasma/look-and-feel/org.lithos.desktop/` — Look-and-Feel
  metadata, defaults, and desktop layout.
- Runtime dependencies: `lithos-branding`, `lithos-skel`,
  `lithos-sddm-theme`, `lithos-plymouth-theme`, plus the verified official
  Plasma 6 packages `plasma-desktop`, `plasma-workspace`, `plasma-nm`,
  `plasma-pa`, `plasma-systemmonitor`, `xdg-desktop-portal-kde`, `qt6-wayland`,
  `breeze`, `papirus-icon-theme`, `sddm`, `dolphin`, `konsole`, `kate`,
  `okular`, and `ark`.

## Activation

`lithos-skel` sets `LookAndFeelPackage=org.lithos.desktop` in the shared
`kdeglobals` template. For an existing account, select **Lithos** in Plasma
System Settings or apply the Look-and-Feel with Plasma's theme tooling. This
package does not own `/etc/sddm.conf`, `/etc/plymouth/plymouthd.conf`, or
shared dotfiles; see `lithos-sddm-theme`, `lithos-plymouth-theme`, and
`lithos-skel` for activation details.

## Source layout

Look-and-Feel sources are package-local symlinks to the canonical files under
`iso/airootfs/usr/share/plasma/look-and-feel/org.lithos.desktop/`.
`scripts/repo-build.sh` dereferences them while staging so clean-chroot builds
see regular files.
