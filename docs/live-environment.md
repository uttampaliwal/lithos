# Live Environment

This page describes what to expect after booting the Lithos ISO.

## Boot media

The ISO supports BIOS and UEFI boot and can be written directly to a USB drive
or copied to a Ventoy USB drive and selected from the Ventoy menu. Secure Boot
is not supported; disable it if the firmware refuses to boot the ISO. If
Ventoy's normal mode fails on a UEFI system, try its GRUB2 mode. Live changes
are in-memory only and are lost on reboot; persistence is not implemented yet.

## Login

The live image boots to **SDDM** with the custom Lithos greeter theme. Autologin
is intentionally disabled so the login screen and theme are exercised. The
default live credentials are also displayed on the SDDM login card.

| Account | Password | Notes |
|---------|----------|-------|
| `lithos` | `lithos` | Primary live user (UID 1000); member of `wheel` and common desktop groups |
| `root` | `lithos` | Emergency/root login on a text console |

`lithos` has passwordless `sudo` in the live session via
`/etc/sudoers.d/lithos` (`%wheel ALL=(ALL:ALL) NOPASSWD: ALL`).

## Desktop session

The current Arch repository Plasma package (`plasma-workspace` 6.8.x) only
provides a **Wayland** Plasma session (`/usr/share/wayland-sessions/plasma.desktop`).
SDDM is configured with `DisplayServer=x11`, which selects the X11 SDDM greeter;
after login, Plasma starts as a Wayland session.

The minimal package list intentionally does not install a full Xorg desktop
stack, though `sddm` pulls in `xorg-server` for the X11 greeter. Both boot
menus include a `nomodeset` entry for basic-graphics troubleshooting. If Plasma
does not start on emulated or unusual graphics hardware, try the `nomodeset`
boot entry and check the logs from a text console.

The custom assets from this repository are installed at:

- SDDM theme: `/usr/share/sddm/themes/lithos/` (selected in `/etc/sddm.conf`); the live-only `theme.conf.user` overlay enables `showLiveHint=true` and the live subtitle, while `packages/lithos-sddm-theme` defaults to `showLiveHint=false`
- Plymouth theme: `/usr/share/plymouth/themes/lithos/` (selected in `/etc/plymouth/plymouthd.conf`)
- Wallpaper: `/usr/share/wallpapers/lithos/contents/images/1920x1080.png`
- Shared user dotfiles: `/usr/share/lithos/skel/` (installed by `lithos-skel` from `[lithos]` and copied to `/etc/skel` and `/home/lithos` by `customize_airootfs.sh`)

## Enabled services

`iso/airootfs/root/customize_airootfs.sh` enables:

- `sddm.service` (default target: `graphical.target`)
- `NetworkManager.service`
- `bluetooth.service`
- `power-profiles-daemon.service`
- `systemd-resolved.service`
- `systemd-timesyncd.service`
- `pacman-init.service`

`pacman-init.service` initializes the pacman keyring on a tmpfs mount at
`/etc/pacman.d/gnupg` and runs `pacman-key --populate archlinux lithos`.
`/etc/pacman.conf` is installed from `/usr/share/lithos/config/pacman.conf`,
which enables the official Arch repositories plus the signed `[lithos]`
repository (`SigLevel = Required DatabaseOptional`) using
`Include = /etc/pacman.d/lithos-mirrorlist` (provided by the installed
`lithos-mirrorlist` package, pointing at the HTTPS GitHub Releases
`repo-x86_64` mirror). All nine Lithos packages are installed from `[lithos]`
and their signatures are verified against the public key in `lithos-keyring`.

Flatpak support is installed (`flatpak` package). During the build,
`iso/airootfs/root/customize_airootfs.sh` attempts to add the system Flathub
remote. If the build or chroot had no network access, add it in the live
session:

```bash
sudo flatpak remote-add --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
```

## Installing to disk

`archinstall` and `arch-install-scripts` are installed in the live image. Launch
the interactive installer with:

```bash
lithos-install
```

`lithos-install` is a small wrapper that checks for `archinstall`, elevates with
`sudo` when run as `lithos`, and passes all arguments through to `archinstall`.
Lithos does not currently ship a custom installer or custom archinstall
configuration, so follow `archinstall` prompts carefully. `archinstall` installs
a standard Arch Linux system with the packages and settings chosen in its
prompts; it does not yet add `[lithos]` to the target's `/etc/pacman.conf` or
install the Lithos packages/branding (`lithos-branding`, themes, `lithpkg`,
and `/etc/os-release` branding are package-owned). Phase 2A adds an
offline-tested installer foundation (`installer/calamares/` core, cleanup, and
fail-closed verifier), but Calamares packaging and live ISO wiring are not yet
done; see [INSTALLER_DESIGN.md](INSTALLER_DESIGN.md) and
[CALAMARES_PACKAGING.md](CALAMARES_PACKAGING.md). Installing to disk can
destroy data; back up anything important and verify the selected disk.

## Package management with lithpkg

`lithpkg` is a thin front-end over the package tools Lithos actually ships. The
canonical source is `tools/lithpkg/lithpkg.py`; `packages/lithpkg/lithpkg.py`
links to it and the `lithpkg` package installs `/usr/bin/lithpkg` from the
signed `[lithos]` repository. Both ISO variants install that package, and there
is no live `/usr/local/bin/lithpkg` copy.

Supported backends:

- **pacman** — native Arch Linux packages from the configured repositories
- **Flatpak** — containerized desktop applications from configured remotes

Examples:

```bash
# Native Arch packages
lithpkg install firefox
lithpkg remove firefox
lithpkg update
lithpkg upgrade
lithpkg search editor
lithpkg info neovim
lithpkg orphans
lithpkg clean

# Health checks
lithpkg doctor

# Flatpak
lithpkg flatpak search firefox
lithpkg flatpak install org.mozilla.firefox
lithpkg flatpak remove org.mozilla.firefox
```

`lithpkg install` uses `pacman -S --needed --noconfirm`; `-f`/`--force` adds
`--overwrite '*'` and should be used carefully. Flatpak operations use the
system installation (`--system`) and the `flathub` remote.

Unsupported formats are rejected with clear errors rather than silently
converted or emulated:

- `.deb` — use a native Arch package or Flatpak, or convert manually with `debtap`
- `.rpm` — use a native Arch package or Flatpak, or extract/convert manually
- `.lpk` — the LPK format is not implemented
- `.snap` — Snap/snapd is not supported

Local Arch package files are also not installed by `lithpkg install`; use
pacman directly:

```bash
sudo pacman -U ./package-name-version-x86_64.pkg.tar.zst
```

`lithpkg` does not install AUR helpers or build AUR packages. Use an AUR helper
or `makepkg` separately if you need AUR software.
