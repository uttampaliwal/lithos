# Lithos

Lithos is an Arch-based Linux distribution built as an
[archiso](https://wiki.archlinux.org/title/Archiso) profile. It produces a
bootable x86_64 live ISO with KDE Plasma 6 (Wayland), a custom SDDM login
theme, a Plymouth boot splash, Lithos-branded GRUB/Syslinux menus, and a small
package management front-end called `lithpkg`.

The project favors a working, reproducible minimal live system over feature
lists: it uses official Arch repositories plus the signed `[lithos]` package
repository, supports BIOS and UEFI boot, and is honest about unsupported
package formats.

## Quick start

On an Arch Linux x86_64 host:

```bash
# 1. Install build and test dependencies (does not modify host lithpkg/Flatpak)
./setup.sh

# 2. Run static checks
make check

# 3. Build the default minimal ISO
make build VARIANT=minimal

# 4. Inspect the output
make iso-info

# 5. Boot in QEMU (BIOS or UEFI)
make test-bios
make test-efi
```

The build does not require `sudo`: `mkarchiso` uses an unprivileged user
namespace when run as a regular user. Output is written to
`out/lithos-0.2.0-x86_64.iso`; the build work directory defaults to
`/var/tmp/lithos-work` (avoid `/tmp` if it is a small tmpfs).

For full instructions, see [docs/building.md](docs/building.md).

## Booting the ISO

Write the ISO to a USB drive, boot it in a virtual machine, or copy it to a
Ventoy USB drive and select it from the Ventoy menu. Both BIOS and UEFI boot
are supported. Secure Boot is not supported; disable it if the firmware refuses
to boot the ISO. If Ventoy's normal mode fails on a UEFI system, try Ventoy's
GRUB2 mode. Verify the ISO checksum before booting.

```bash
# Example: write the default ISO to a USB device (replace /dev/sdX)
sudo dd if=out/lithos-0.2.0-x86_64.iso of=/dev/sdX bs=4M status=progress oflag=sync
```

Live changes are in-memory only and are lost on reboot; persistence is not
implemented yet.

## Features

- **Arch Linux base + signed `[lithos]` repository** — `core`, `extra`, and
  `multilib` plus the signed `[lithos]` repo (`SigLevel = Required DatabaseOptional`,
  public key in `lithos-keyring`, active HTTPS mirror in `lithos-mirrorlist`)
  configured in `iso/pacman.conf`
- **KDE Plasma 6** — current Arch Plasma packages; the session is Wayland
  (SDDM uses the X11 greeter to launch it)
- **Custom branding** — SDDM greeter (`Main.qml`), Plymouth boot theme,
  GRUB and Syslinux menus, wallpapers, and shared user dotfiles
- **BIOS + UEFI boot** — Syslinux for BIOS and GRUB for UEFI, plus loopback
  boot configuration
- **Minimal and full variants** — selected at build time with
  `VARIANT=minimal|full` (minimal is the default)
- **Live environment ready to use** — live user, passwordless sudo for `wheel`,
  NetworkManager, Bluetooth, PipeWire, Flatpak, Firefox, and common tools
- **`lithpkg`** — a clear wrapper around `pacman` and `flatpak`
- **Installer access** — `lithos-install` launches stock `archinstall` on the live ISO; the Phase 2A installer foundation and Phase 2B-1 Calamares package sources (selected-username validation/reservation, Offline/Online policy, Btrfs/ext4/LUKS2 layout rendering, firewalld, opt-in `paru`, fail-closed cleanup and `lithos_verify`, Calamares job wrappers, pinned `lithos-calamares` + config PKGBUILDs, offline tests) are in-tree but not yet clean-chroot published or ISO-wired
- **Package repository** — eleven package source directories under `packages/`:
  the nine published canonical PKGBUILDs (`lithpkg`, `lithos-branding`,
  `lithos-skel`, `lithos-sddm-theme`, `lithos-plymouth-theme`,
  `lithos-desktop-kde`, `lithos-hooks`, `lithos-mirrorlist`, and the public
  `lithos-keyring` package) plus pre-publication `lithos-calamares` and
  `lithos-calamares-config`. Both ISO variants install the nine published
  packages from the signed GitHub Releases `[lithos]`
  repository. `iso/airootfs/` is strictly live-only, and `scripts/build-iso.sh`
  installs with a disposable public-only build keyring. `scripts/repo-build.sh`
  (dependency-ordered `--dry-run` planning and local dependency `-I` injection
  into clean-chroot copies) builds the repository, and `scripts/package-smoke.sh`
  runs an unprivileged CI smoke build/sign/stage/publication-preflight with a
  throwaway temporary GPG key. The signed `repo-x86_64` release was refreshed
  on 2026-12-29 with the six `0.2.0-2` packages plus three unchanged baseline
  packages (22 assets total); both the minimal and full serial ISOs passed the
  22-check QEMU BIOS/UEFI smoke tests, including no failed systemd units and
  live `pacman -Syu` syncing `[lithos]`. Offline key-custody verification, full
  Plasma-login/manual visual checks, and archive-level `namcap` follow-ups
  remain pending (see `docs/PHASE1C_CHECKLIST.md`). `lithos-branding` has an
  in-tree `0.2.0-3` dependency fix (`hicolor-icon-theme`) pending clean-chroot
  rebuild/signing/republish.
- **GPL-3.0-only** — see [LICENSE](LICENSE)

## Live credentials

Autologin is intentionally disabled so the SDDM login screen is shown. The
default live credentials are also displayed on the SDDM login card.

| Account | Password | Notes |
|---------|----------|-------|
| `lithos` | `lithos` | Default live user (UID 1000), member of `wheel`; passwordless sudo |
| `root` | `lithos` | Root console login |

See [docs/live-environment.md](docs/live-environment.md) for session details,
enabled services, `lithpkg` usage, and installation notes.

## Package variants

| Variant | Package list | Direct packages | Notes |
|---------|--------------|-----------------|-------|
| `minimal` (default) | `iso/packages.x86_64.minimal` | 88 | Plasma 6 Wayland essentials, Firefox, Flatpak, `archinstall`, `firewalld`, nine `[lithos]` packages |
| `full` | `iso/packages.x86_64` | 195 | Adds KDE applications, Xorg packages, development tools, extra fonts, and more |

Select at build time:

```bash
make build VARIANT=minimal   # default -> out/lithos-0.2.0-x86_64.iso
make build VARIANT=full OUT_DIR=out/full  # keep both ISOs side by side
```

Both package lists are checked for duplicates and coverage of every local
`packages/` entry by `make check`; use `make check-packages` to verify every
non-local entry exists in the configured Arch repositories.

## Package management: `lithpkg`

`lithpkg` wraps the two package systems Lithos actually supports:

- **pacman** — native Arch packages
- **Flatpak** — desktop applications from configured Flatpak remotes

```bash
lithpkg install neovim
lithpkg remove neovim
lithpkg search editor
lithpkg info bash
lithpkg update
lithpkg upgrade
lithpkg orphans
lithpkg clean
lithpkg doctor
lithpkg flatpak search firefox
lithpkg flatpak install org.mozilla.firefox
```

Unsupported formats are rejected explicitly rather than silently emulated:

| Format | Status |
|--------|--------|
| `.deb` | Not supported; use Arch packages/Flatpak or convert manually with `debtap` |
| `.rpm` | Not supported; use Arch packages/Flatpak or extract/convert manually |
| `.lpk` | Not implemented |
| `.snap` | Snap/snapd is not installed or supported |
| Local `.pkg.tar.*` | Use `sudo pacman -U <file>` directly |

The canonical source is `tools/lithpkg/lithpkg.py`. `packages/lithpkg/` links to
it and installs `/usr/bin/lithpkg` from the signed `[lithos]` repository; both
ISO variants install that package, and there is no live `/usr/local/bin/lithpkg`
copy.

## Installing Lithos to disk

The live ISO includes `archinstall` and a small launcher:

```bash
lithos-install
```

`lithos-install` elevates with `sudo` if needed and executes `archinstall`.
There is no custom installer or unattended answer file yet; review
`archinstall` prompts carefully before writing to a disk. `archinstall`
installs a standard Arch Linux system with the packages and settings chosen in
its prompts; it does not yet add `[lithos]` to the target's `/etc/pacman.conf`
or install the Lithos packages/branding (`lithos-branding`, themes, `lithpkg`,
and `/etc/os-release` branding are package-owned). The Phase 2 design contract
(Offline/Online modes, Btrfs/LUKS2, bootloader/snapshot strategy, and
fail-closed live-cleanup verification) is documented in
`docs/INSTALLER_DESIGN.md`. Phase 2A implements and offline-tests the installer
core, cleanup, verifier, and Calamares job wrappers under
`installer/calamares/`; Phase 2B-1 adds pre-publication pinned
`lithos-calamares` and `lithos-calamares-config` PKGBUILDs. Calamares is absent
from official Arch repositories, so the pinned `v3.3.14` build options,
dependency checks, `.asc` verification status, and clean-chroot publication
gates are documented in `docs/CALAMARES_PACKAGING.md`. The live ISO still ships
`archinstall` until Phase 2B-2 ISO wiring lands.

## Building and testing

Requirements: an Arch Linux x86_64 host, network access during the build, and
enough disk space for the work directory and ISO. `setup.sh` (a thin wrapper
around `scripts/setup-host.sh`) installs `archiso`, `arch-install-scripts`,
`archlinux-keyring`, `gnupg`, QEMU (`qemu-desktop`), OVMF (`edk2-ovmf`), `grub`,
`squashfs-tools`, `libisoburn`, `mtools`, `dosfstools`, `base-devel`, `devtools`,
`namcap`, `shellcheck`, `python-pytest`, `python-yaml`, `python`, `make`, and
related tools.
`make build` delegates to `scripts/build-iso.sh`, which creates a disposable
build-only pacman keyring (`scripts/prepare-build-keyring.sh`) containing the
Arch Linux and public Lithos keys and passes the generated config to
`mkarchiso -C`; no production signing key is needed to build an ISO.

```bash
make check
make test-unit
scripts/repo-build.sh --dry-run     # dependency order + clean-chroot -I plan
make repo-build REPO_ARGS=--local   # local repo in build/repo/x86_64 (makepkg --nodeps; no sudo)
scripts/package-smoke.sh --skip lithos-calamares  # CI lightweight smoke + throwaway-key preflight
scripts/package-smoke.sh            # all packages on a host with Calamares build deps
scripts/prepare-build-keyring.sh --help  # disposable public-only build keyring helper
make build VARIANT=minimal          # delegates to scripts/build-iso.sh
make iso-info
make test-bios
make test-efi
```

`make test-unit` runs the offline `lithpkg`, hooks, repo-build,
publication-check, and installer core/verifier/wrapper pytest suites (requires
`pytest`); `make check` also runs them when `pytest` is installed and skips
them with a notice otherwise, validates installer YAML when PyYAML is
installed, and runs
`ruff check`/`ruff format --check` when ruff is installed (CI always enforces
both). Maintainer-signed clean-chroot builds via `extra-x86_64-build` produced
the refreshed `0.2.0-2` packages published to `repo-x86_64`; the unprivileged
CI package smoke uses `--local`.

For automated headless boot verification, build an ISO with a serial console
and run the smoke test in BIOS or UEFI mode:

```bash
make build KERNEL_PARAMS="quiet splash cow_spacesize=50% console=ttyS0"
scripts/qemu-smoke.sh bios
scripts/qemu-smoke.sh efi
```

Useful overrides:

```bash
make build VARIANT=full WORK_DIR=/var/tmp/lithos-work OUT_DIR=out/full
make build KERNEL_PARAMS="quiet splash cow_spacesize=50% console=ttyS0"
make test-bios QEMU_MEM=8192 QEMU_SMP=8
make clean
```

Testing details, headless QEMU notes, and expected boot checks are in
[docs/testing.md](docs/testing.md).

## Project structure

```
lithos/
├── iso/                           # Archiso profile
│   ├── profiledef.sh              # ISO metadata, boot modes, variant selection, permissions
│   ├── pacman.conf                # Build-time pacman configuration (Arch + [lithos])
│   ├── packages.x86_64.minimal    # Default minimal package list
│   ├── packages.x86_64            # Full package list
│   ├── airootfs/                  # Strictly live-only filesystem overlay (13 files)
│   │   ├── etc/
│   │   │   ├── mkinitcpio.conf.d/ # archiso initramfs hooks (Plymouth, archiso)
│   │   │   ├── pacman.d/          # Live mirrorlist and mirror-uncomment hook
│   │   │   ├── plymouth/          # Plymouth daemon configuration
│   │   │   ├── sddm.conf          # SDDM configuration (Lithos theme, no autologin)
│   │   │   ├── sudoers.d/lithos   # Passwordless sudo for wheel in the live session
│   │   │   ├── systemd/system/    # pacman-init service and keyring tmpfs mount
│   │   │   └── resolv.conf        # Symlink to systemd-resolved stub at runtime
│   │   ├── root/customize_airootfs.sh # Live user, services, initramfs, Flatpak setup
│   │   ├── usr/local/bin/         # lithos-install launcher
│   │   └── usr/share/
│   │       ├── lithos/config/pacman.conf # Live pacman config ([lithos] include)
│   │       └── sddm/themes/lithos/theme.conf.user # Live-only credential hint
│   ├── grub/                      # UEFI GRUB menu, loopback config, and theme assets
│   └── syslinux/                  # BIOS Syslinux menu and splash image
├── packages/                      # Canonical PKGBUILDs for the signed [lithos] repo
│   ├── lithpkg/                   # /usr/bin/lithpkg (symlink to tools/lithpkg/lithpkg.py)
│   ├── lithos-branding/           # os-release, wallpaper, branding hook
│   ├── lithos-skel/               # dotfiles under /usr/share/lithos/skel/
│   ├── lithos-sddm-theme/         # Qt6 SDDM theme (showLiveHint=false default)
│   ├── lithos-plymouth-theme/     # Plymouth boot splash theme
│   ├── lithos-desktop-kde/        # Plasma 6 meta-package + Look-and-Feel
│   ├── lithos-hooks/              # Guarded Plymouth/systemd-boot pacman hooks
│   ├── lithos-mirrorlist/         # /etc/pacman.d/lithos-mirrorlist (active HTTPS mirror)
│   └── lithos-keyring/            # public pacman keyring for [lithos]
├── tools/lithpkg/lithpkg.py       # Canonical lithpkg implementation
├── scripts/
│   ├── build-iso.sh               # mkarchiso wrapper with disposable build keyring
│   ├── package-smoke.sh           # Ephemeral-key build/sign/stage/publish smoke
│   ├── prepare-build-keyring.sh   # Build-only Arch+Lithos public pacman keyring
│   ├── qemu-smoke.sh              # Headless serial QEMU BIOS/UEFI smoke test
│   ├── repo-build.sh              # Build local packages + repo-add DB
│   ├── repo-publish-check.sh      # Flat staging + pinned-signature preflight
│   └── setup-host.sh              # Arch build dependency setup
├── tests/unit/test_lithpkg.py     # Offline lithpkg pytest suite
├── tests/unit/test_lithos_hooks.py # Offline hook-script pytest suite
├── tests/unit/test_lithos_keyring.py # Offline keyring package checks
├── tests/unit/test_repo_build.py  # Offline repo-build planning/dependency tests
├── docs/                          # Building, Phase 1C checklists, live environment, and QEMU testing guides
├── Makefile                       # Checks, unit tests, build, ISO info, QEMU tests, clean
├── setup.sh                       # Compatibility wrapper for scripts/setup-host.sh
├── LICENSE                        # GNU GPL v3.0-only
└── README.md
```

## Customization

- **Packages**: edit `iso/packages.x86_64.minimal` or `iso/packages.x86_64`, then
  run `make check` / `make check-packages` before building.
- **Theming**: edit `packages/lithos-sddm-theme/`,
  `packages/lithos-plymouth-theme/`, and `iso/grub/themes/lithos/`. User
  dotfiles live canonically in `packages/lithos-skel/`. Live-only SDDM
  overrides stay in `iso/airootfs/usr/share/sddm/themes/lithos/theme.conf.user`.
- **ISO metadata**: edit `iso_name`, `iso_label`, `iso_version`, `iso_publisher`,
  and `install_dir` in `iso/profiledef.sh`; keep `Makefile`,
  `iso/airootfs/root/customize_airootfs.sh`,
  `iso/airootfs/usr/share/sddm/themes/lithos/theme.conf.user`,
  `packages/lithos-branding/os-release`, and
  `packages/lithos-branding/branding.json` in sync (`make check` verifies).
- **Live configuration**: edit `iso/airootfs/root/customize_airootfs.sh` and
  files under `iso/airootfs/etc/`.

## Roadmap

### Phase 1 — Bootable minimal live system (complete)

- [x] Working archiso profile with BIOS Syslinux and UEFI GRUB boot modes
- [x] Minimal and full package lists using official Arch repositories plus the signed `[lithos]` repository
- [x] Live user, sudo, display manager, networking, and keyring initialization
- [x] Custom SDDM login theme, Plymouth splash, GRUB/Syslinux menus, wallpaper
- [x] `lithpkg` wrapper with explicit unsupported-format handling
- [x] `archinstall` launcher (`lithos-install`)
- [x] Non-root build/test workflow, setup script, Makefile, and docs
- [x] BIOS and UEFI QEMU boot verification

### Phase 2 — Polish

- [x] Documentation and GPL-3.0 license
- [x] Phase 2A installer foundation in-tree: selected-username validation/reservation, Offline/Online policy, Btrfs/ext4/LUKS2 layout rendering, firewalld zone XML, opt-in `paru`, fail-closed cleanup, `lithos_verify` invariant gate, Calamares job wrappers, `users.conf`/`removeuser.conf`, and offline pytest coverage
- [x] Phase 2B-1 Calamares package sources in-tree: pinned `lithos-calamares` and `lithos-calamares-config` PKGBUILDs, `.SRCINFO`, installed-layout tests, and CI smoke skip policy (clean-chroot build/sign/publish pending; `firewalld` added to the minimal package list but no ISO rebuilt yet)
- [ ] Publish Calamares packages, wire the live ISO installer, and validate installs in QEMU (Phase 2B-2; see `docs/CALAMARES_PACKAGING.md`)
- [ ] Additional desktop defaults and first-run configuration
- [ ] Custom archinstall configuration or guided installer
- [ ] Persistence options for live media
- [ ] Additional tested flavours

### Phase 3 — Advanced features

- [x] Custom pacman repository for Lithos packages (signed GitHub Releases
      `repo-x86_64` refreshed on 2026-12-29 with six `0.2.0-2` packages + three
      unchanged baseline packages, 22 assets total; minimal and full serial
      ISOs passed 22-check QEMU BIOS/UEFI smoke; offline key-custody checks and
      full Plasma-login/manual visual checks pending)
- [ ] Signed repository/database and release automation
- [ ] Additional architectures or flavours (Hyprland, COSMIC, immutable, etc.)

## Contributing

1. Fork the repository and create a feature branch.
2. Run `make check` and, when possible, a QEMU boot test.
3. Keep package lists limited to official Arch repositories plus the signed
   `[lithos]` repository, and keep documentation accurate about what works.
4. Commit your changes and open a pull request.

## License

Lithos is licensed under the GNU General Public License v3.0 only
(GPL-3.0-only). See [LICENSE](LICENSE) for the full text.

## Acknowledgments

- Arch Linux and the archiso project
- KDE Plasma and the KDE community
- The wider free software community
