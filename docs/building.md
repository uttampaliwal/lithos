# Building Lithos

Lithos is an [archiso](https://wiki.archlinux.org/title/Archiso) profile. The
build produces a live x86_64 ISO with both BIOS and UEFI boot support.

## Prerequisites

- An Arch Linux x86_64 host with Arch repositories enabled
- At least ~20 GiB of free disk space for the build work directory and output
- Network access during the build to download packages and keyrings
- An x86_64 CPU; KVM is strongly recommended for testing, not required for building

The work directory **must not be on a small tmpfs**. The Makefile defaults to
`/var/tmp/lithos-work`; override it with `WORK_DIR=...` if needed.

## Install build dependencies

```bash
./setup.sh
```

`setup.sh` is a thin compatibility wrapper around `scripts/setup-host.sh`,
which installs the build and QEMU test packages with `pacman`. It does not
install `lithpkg` into `/usr/local/bin`, does not change your host mirrorlist,
and does not configure host Flatpak remotes.

The required host tools are:

- `archiso` and `arch-install-scripts` (`mkarchiso`, `pacstrap`, `arch-chroot`)
- `cpio`, `gzip`, `zstd`, `libarchive`
- `squashfs-tools`, `libisoburn` (`xorriso`), `mtools`, `dosfstools`, `e2fsprogs`
- `grub` (`grub-mkstandalone`, `grub-script-check`)
- `qemu-desktop` and `edk2-ovmf` for BIOS/UEFI QEMU testing
- `make`, `git`, `python`

## Package variants

Choose a package list with `VARIANT`:

| Variant | Package list | Description |
|---------|--------------|-------------|
| `minimal` (default) | `iso/packages.x86_64.minimal` | Minimal Plasma 6 Wayland live environment with core tools, Firefox, Flatpak, and `archinstall` |
| `full` | `iso/packages.x86_64` | Larger Plasma 6 environment with extra KDE applications, development tools, Xorg packages, and extra fonts |

`iso/profiledef.sh` maps `LITHOS_VARIANT` to the package list. Both lists use
only packages from the configured official Arch repositories (`core`, `extra`,
`multilib`).

## Build the ISO

```bash
# Run static checks first (optional but recommended)
make check

# Build the default minimal variant
make build

# Or explicitly choose a variant
make build VARIANT=minimal
make build VARIANT=full
```

Each `make build` starts from a clean `WORK_DIR`; any previous build tree in
that path is removed first. This avoids stale `mkarchiso` run markers or files
from an earlier build. Builds do **not** need `sudo`: when invoked as a normal
user, `mkarchiso` uses an unprivileged user namespace through `unshare`, and
the Makefile uses the same mapping when cleaning up files owned by subordinate
UIDs.

Output: `out/lithos-0.2.0-x86_64.iso` (the exact name may include the version
from `iso/profiledef.sh`).

The archiso profile is located under `iso/` (`PROFILE_DIR=iso` is the default).
Useful Make variables:

```bash
make build VARIANT=minimal WORK_DIR=/var/tmp/lithos-work OUT_DIR=out
make build KERNEL_PARAMS="quiet splash cow_spacesize=50% console=ttyS0"
make build PROFILE_DIR=iso
make iso-info
make clean
```

`KERNEL_PARAMS` is appended to every BIOS and UEFI boot entry and defaults to
`quiet splash cow_spacesize=50%`. `cow_spacesize` sizes the live writable
overlay (tmpfs) as a percentage of RAM, so package installs and normal live use
do not hit archiso's 256 MiB default. Overriding `KERNEL_PARAMS` replaces the
whole default, including `cow_spacesize`; keep it in the override if you want
the larger overlay. Adding `console=ttyS0` is useful for serial debugging.

The build log from `mkarchiso` shows package installation, `customize_airootfs.sh`
output, initramfs generation, bootloader setup, and ISO creation.

## What the build does

1. Copies `iso/airootfs/` into the new root filesystem.
2. Installs the packages from the selected list with `pacstrap`.
3. Runs `iso/airootfs/root/customize_airootfs.sh` inside the chroot to:
   - write Lithos identity, locale, and pacman configuration
   - build initramfs images with Plymouth and archiso hooks
   - create and configure the live `lithos` user and passwordless-wheel sudo rule
   - enable SDDM, NetworkManager, Bluetooth, power profiles, resolved, timesyncd,
     and live pacman keyring initialization
   - try to add the Flathub Flatpak remote (best effort; requires network)
4. Builds the SquashFS image and BIOS Syslinux / UEFI GRUB boot files.
5. Creates the hybrid ISO with `xorriso`.

## Static checks

```bash
make check          # shell/Python/GRUB/QML syntax, lithpkg mirror, duplicate packages, unit tests if pytest is available
make test-unit      # lithpkg unit tests (requires pytest / python-pytest)
make check-packages # verify every package list entry exists in the Arch repos
```

`make check` skips `grub-script-check`, `qmllint`, or the pytest unit tests if
those optional tools are not installed (install `python-pytest` to run them
locally; CI runs `make test-unit` explicitly). `make check-packages` needs a
synced host pacman database (`sudo pacman -Sy` if it is stale or missing).

The automated headless smoke test in `scripts/qemu-smoke.sh` needs an ISO built
with `console=ttyS0`; see [Testing in QEMU](testing.md#automated-serial-smoke-test).

## Cleaning

```bash
make clean
```

This removes `$(WORK_DIR)` and `$(OUT_DIR)` without `sudo`. Files created by
an unprivileged `mkarchiso` run may be owned by subordinate UIDs, so
`make clean` removes them inside `unshare --map-auto --map-root-user` when user
namespaces are available. If the work or output directory was created by a
root build, remove it yourself or choose another path.

## Documentation

- [Live environment and package management](live-environment.md)
- [Testing in QEMU](testing.md)
