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
- `archlinux-keyring`, `gnupg`, and `pacman-key` (for the build-only keyring helper)
- `cpio`, `gzip`, `zstd`, `libarchive`
- `squashfs-tools`, `libisoburn` (`xorriso`), `mtools`, `dosfstools`, `e2fsprogs`
- `grub` (`grub-mkstandalone`, `grub-script-check`)
- `qemu-desktop` and `edk2-ovmf` for BIOS/UEFI QEMU testing
- `make`, `git`, `python`
- `base-devel` and `devtools` (`extra-x86_64-build`) for clean-chroot package builds
- `namcap`, `shellcheck`, `python-pytest`, `python-yaml`, and `ruff` for optional/CI checks

## Package variants

Choose a package list with `VARIANT`:

| Variant | Package list | Description |
|---------|--------------|-------------|
| `minimal` (default) | `iso/packages.x86_64.minimal` | 88 direct packages: minimal Plasma 6 Wayland live environment with core tools, Firefox, Flatpak, `archinstall`, `firewalld`, and all nine `[lithos]` packages |
| `full` | `iso/packages.x86_64` | 195 direct packages: larger Plasma 6 environment with extra KDE applications, development tools, Xorg packages, extra fonts, and all nine `[lithos]` packages |

`iso/profiledef.sh` maps `LITHOS_VARIANT` to the package list. Both lists use
packages from the configured official Arch repositories (`core`, `extra`,
`multilib`) plus the signed `[lithos]` repository.

## Package repository (`[lithos]`)

There are eleven package source directories under `packages/`. The nine
published canonical PKGBUILDs are `lithpkg`, `lithos-branding`,
`lithos-skel`, `lithos-sddm-theme`, `lithos-plymouth-theme`,
`lithos-desktop-kde`, `lithos-hooks`, `lithos-mirrorlist` (active HTTPS GitHub
Releases `repo-x86_64` mirror, `0.2.0-2`), and `lithos-keyring` (public release
key, pinned master ownertrust, empty revoked list, and guarded
`pacman-key --populate lithos` install scriptlet; see
`packages/lithos-keyring/README.md` for key ceremony and trust policy). The
two pre-publication Phase 2B-1 packages are `lithos-calamares` and
`lithos-calamares-config`; they are not yet in the ISO package lists. Shared
installed-system assets live canonically in these package directories as
regular files, except the reviewed symlinks
`packages/lithpkg/lithpkg.py -> ../../tools/lithpkg/lithpkg.py` and the
top-level `packages/lithos-calamares-config/` links into
`installer/calamares/`; `scripts/repo-build.sh` dereferences them while
staging. `iso/airootfs/` is strictly live-only. `lithos-hooks` provides guarded Plymouth theme selection and
systemd-boot ESP refresh hooks without duplicating upstream
mkinitcpio/snap-pac/GRUB hooks; the Plymouth selection hook runs at priority 80
without `-R`, and `lithos-plymouth-theme` ships a trigger-only mkinitcpio install
file so upstream `90-mkinitcpio-install.hook` rebuilds the initramfs once
afterward. Build them into a local pacman repository under
`build/repo/x86_64/` (gitignored):

```bash
# Inspect dependency-ordered plan and clean-chroot -I arguments without building
scripts/repo-build.sh --dry-run

# Quick local build without sudo (makepkg --nodeps --noconfirm; skips dependency checks)
make repo-build REPO_ARGS=--local

# Clean-chroot build; default when extra-x86_64-build (devtools) is installed.
# This mode uses sudo to manage the chroot and is authoritative for dependency checks.
make repo-build

# Build selected packages and regenerate their .SRCINFO files
scripts/repo-build.sh --local --srcinfo lithpkg lithos-branding

# Write to an alternate repo directory
scripts/repo-build.sh --local --repo-dir /path/to/repo/x86_64
```

`scripts/repo-build.sh`:

- validates each PKGBUILD with `bash -n` and `makepkg --printsrcinfo`, and only
  updates `.SRCINFO` when `--srcinfo` is passed
- derives local dependency edges from `makepkg --printsrcinfo`, topologically
  sorts the requested/full `packages/*` set, fails clearly on dependency cycles
  or missing local packages, and supports `--dry-run`/`--print-plan` without
  invoking sudo/devtools or creating repo/work directories
- runs `namcap` on the PKGBUILD and built package archives when `namcap` is
  installed
- builds in a clean chroot with `extra-x86_64-build` when available (or uses
  `--clean-chroot` to require it), with `--local` forcing local
  `makepkg --nodeps --noconfirm` (dependencies are not installed automatically,
  so this works without sudo on hosts missing optional runtime dependencies;
  clean-chroot builds remain authoritative). In clean-chroot mode, verified
  archives for local dependencies from the current run or `$REPO_DIR` are passed
  to the disposable chroot copy as
  `extra-x86_64-build -- -I <absolute-package-path> ...`; the shared chroot
  root and host pacman configuration are never modified
- creates `lithos.db.tar.gz` / `lithos.files.tar.gz` with `repo-add`
- signs package archives and the database only when `LITHOS_GPG_KEY` is set to
  a GPG key ID/fingerprint (`gpg` detached signatures + `repo-add -s -v`).
  When unset, it prints an explicit **unsigned local-development-only** warning
- runs as a regular user; `--clean-chroot` invokes `extra-x86_64-build` with
  `sudo` internally

```bash
# Signed repository (ephemeral test key example; do not commit private keys)
LITHOS_GPG_KEY=0123456789ABCDEF scripts/repo-build.sh --local

# End-to-end local packaging smoke: builds all packages with `--local`, signs
# with a throwaway key generated in a temporary GNUPGHOME, stages flat files
# with `cp -L`, and runs repo-publish-check.sh with the pinned fingerprint.
# In a minimal container without the Calamares C++ build stack, skip only the
# heavy package; its authoritative gate is the clean chroot.
scripts/package-smoke.sh --skip lithos-calamares
```

`scripts/package-smoke.sh` runs unprivileged and deletes its temporary
repository, staging directory, and throwaway signing key on exit; it never
touches committed files or production keys. CI runs the lightweight variant
with `--skip lithos-calamares`, while `make check` now
also runs Python AST checks plus `ruff check` and `ruff format --check` over
`tools/`, `installer/`, and `tests/` when `ruff` is installed (CI always
enforces both), and parses the installer YAML descriptors and module configs
(`settings.conf`, `users.conf`, `removeuser.conf`, `module.desc`,
`branding.desc`) when PyYAML (`python-yaml`) is installed (CI installs it).

`packages/lithos-branding` has an in-tree `0.2.0-3` dependency fix adding the
missing `hicolor-icon-theme` runtime dependency with regenerated `.SRCINFO`.
It has not yet been rebuilt in a clean chroot, signed, or republished to
`repo-x86_64`; the signed repository still serves `0.2.0-2`. See
[PHASE1C_CHECKLIST.md](PHASE1C_CHECKLIST.md) and
[packages/README.md](../packages/README.md).

### Repository publication preflight (Phase 1C)

`repo-add` writes symlinks such as `lithos.db -> lithos.db.tar.gz` and
`lithos.db.sig -> lithos.db.tar.gz.sig`. GitHub Releases serves files as flat
filenames, does not preserve symlinks, and rejects assets of 2 GiB or larger
(ADR-0013). Stage regular copies before publishing and check them:

```bash
mkdir -p build/publish
cp -L build/repo/x86_64/lithos.db build/repo/x86_64/lithos.db.sig \
      build/repo/x86_64/lithos.files build/repo/x86_64/lithos.files.sig \
      build/repo/x86_64/*.pkg.tar.* build/publish/

# Use a GNUPGHOME/keyring containing the public key that signed the repo, and
# pin the expected signer fingerprint (required; ambient keyring trust is not
# enough). LITHOS_GPG_KEY can be used instead of --gpg-key.
GNUPGHOME=/path/to/verification-keyring \
  scripts/repo-publish-check.sh --repo-dir build/publish \
    --gpg-key 0123456789ABCDEF0123456789ABCDEF01234567
```

The check rejects symlinks, empty files, missing or orphaned `.sig` files,
invalid or wrong-signer GPG signatures (including any package archive in the
directory), raw `lithos.db.tar.*`/`lithos.files.tar.*` duplicates, and any asset
`>= 2 GiB` (the exact 2147483648-byte boundary fails). It requires at least one
package archive, pins every signature to the exact `--gpg-key`/`LITHOS_GPG_KEY`
fingerprint (or a subkey certified by it), and verifies `lithos.db`
bidirectionally: every staged package archive must be listed in `lithos.db`
and every `lithos.db` `%FILENAME%` entry must exist as a regular file in the
staging directory. The pinned public key must be in the active GPG keyring;
the script never creates or reads production private keys and never writes to
the repository directory.

`scripts/package-smoke.sh` exercises this publication path end to end on every
CI run: it builds all `packages/*` with `scripts/repo-build.sh --local`, signs
with a temporary key generated inside its own `GNUPGHOME`, stages regular files
with `cp -L`, and runs `scripts/repo-publish-check.sh` pinned to that throwaway
fingerprint. The temporary key and artifacts are deleted on exit and are never
committed or uploaded. This is local `makepkg --nodeps` validation only; it does
not replace real signed clean-chroot builds.

### `[lithos]` ISO wiring and build-only keyring

The ISO now consumes `[lithos]` in both variants:

- `iso/pacman.conf` adds `[lithos]` with
  `SigLevel = Required DatabaseOptional` and the explicit HTTPS server
  `https://github.com/uttampaliwal/lithos/releases/download/repo-x86_64`.
- The live `/usr/share/lithos/config/pacman.conf` adds the same section with
  `Include = /etc/pacman.d/lithos-mirrorlist`, provided by the installed
  `lithos-mirrorlist` package.
- `pacman-init.service` runs `pacman-key --init` and
  `pacman-key --populate archlinux lithos` against the live tmpfs keyring, so
  the live keyring contains the pinned Lithos fingerprint and verifies
  `[lithos]` signatures.
- `scripts/prepare-build-keyring.sh` creates a disposable build-only pacman
  keyring/GPGDir containing the Arch Linux public keyring (`pacman-key
  --populate-from`) and the public `packages/lithos-keyring/lithos.gpg` key,
  with an ephemeral local pacman master key. It never touches production
  signing keys and never copies a private key. `scripts/build-iso.sh` uses it
  to generate a temporary `pacman.conf` passed to `mkarchiso -C` and cleans up
  on exit; `make build` delegates to `scripts/build-iso.sh`.
- Both `iso/packages.x86_64.minimal` and `iso/packages.x86_64` list the nine
  published `[lithos]` packages (no duplicates). `make check` enforces coverage
  of every published `packages/*/PKGBUILD`, with an explicit pre-publication
  exclusion for `lithos-calamares` and `lithos-calamares-config`; it also
  asserts those two are not accidentally added to ISO lists before Phase 2B-2.

Fresh build-host key trust: `make build` does **not** require importing the
Lithos release public key into the host's `/etc/pacman.d/gnupg` keyring.
`scripts/build-iso.sh` calls `scripts/prepare-build-keyring.sh`, which reads
`packages/lithos-keyring/lithos.gpg` and `lithos-trusted`, populates a
disposable keyring with those public keys plus the Arch Linux keyrings from
`/usr/share/pacman/keyrings/archlinux.gpg` (installed by `archlinux-keyring` via
`./setup.sh`), generates an ephemeral local pacman master key inside that
disposable keyring, and passes the resulting `pacman.conf` to `mkarchiso -C`.
No host keyring modification or production private key is needed, and
signature verification remains `SigLevel = Required DatabaseOptional`.

If you bypass `scripts/build-iso.sh` and invoke `mkarchiso`/`pacstrap`
manually, you must provide an equivalent trusted keyring. On a fresh Arch host
using the system keyring, import and trust the public Lithos release key before
building (never disable signature checks):

```bash
sudo pacman-key --init
sudo pacman-key --populate archlinux
sudo pacman-key --populate-from "$PWD/packages/lithos-keyring" --populate lithos
pacman-key --list-keys A47983A166F45DCE40B4F1023275A3B627D50F47
```

The maintainer refreshed and published the signed GitHub Releases repository
(`repo-x86_64`, pinned master fingerprint
`A47983A166F45DCE40B4F1023275A3B627D50F47`) on 2026-12-29. The release now
contains exactly 22 flat assets: the six `0.2.0-2` packages
(`lithos-mirrorlist` and the five rebranded packages), the three unchanged
baseline packages (`lithos-hooks 0.2.0-1`, `lithos-keyring 0.2.0-1`,
`lithpkg 1.0.0-1`), and `lithos.db`/`lithos.files` plus signatures.
`scripts/repo-publish-check.sh` passed for the `cp -L` staging set
(`11 assets and 11 signatures validated`), remote metadata matched the staged
bytes and verified signatures, and the obsolete `0.2.0-1` assets were removed
only after verification. For future refreshes, stage only the nine current
package archives plus metadata; the preflight rejects missing/orphaned
signatures and stale archives not listed in `lithos.db`. The signed build,
preflight, safe-order upload, and QEMU runbook is recorded in
[PHASE1C_CHECKLIST.md](PHASE1C_CHECKLIST.md#maintainer-steps-used-to-finish-phase-1c-verification-completed-2026-12-29).

Both the minimal and full serial ISOs built against the refreshed repository
and passed the 22-check QEMU BIOS/UEFI smoke tests (including no failed
systemd units and live `pacman -Syu` syncing the signed `[lithos]`
repository); SDDM screendumps confirmed the Riven Crest theme and live-login
hint for both variants. Remaining: full Plasma-login and manual GRUB/Plymouth
visual checks, production signing/offline key-backup and revocation custody
verification, and the archive-level `namcap` follow-up recorded in the
checklist.

Dependency-ordered repo-aware clean-chroot planning and `-I` dependency
injection are implemented
and covered offline by `tests/unit/test_repo_build.py` and `--dry-run`; the
maintainer completed the signed clean-chroot baseline and `0.2.0-2` refresh.
The actionable checklist with recorded evidence is in
[PHASE1C_CHECKLIST.md](PHASE1C_CHECKLIST.md). The SDDM package defaults to
`showLiveHint=false`; the live ISO enables the live credential hint with the
live-only `iso/airootfs/usr/share/sddm/themes/lithos/theme.conf.user` overlay.
Distro versions stay synced in `Makefile`, `iso/profiledef.sh`,
`iso/airootfs/usr/share/sddm/themes/lithos/theme.conf.user`,
`packages/lithos-branding/os-release`, `packages/lithos-branding/branding.json`,
and `packages/lithos-branding/PKGBUILD`; `make check` verifies this.

## Build the ISO

```bash
# Run static checks first (optional but recommended)
make check

# Build the default minimal variant
make build

# Or explicitly choose a variant (use a separate OUT_DIR to keep both ISOs)
make build VARIANT=minimal
make build VARIANT=full OUT_DIR=out/full
```

Each `make build` delegates to `scripts/build-iso.sh`, which creates a
temporary build-only keyring/public-only `pacman.conf` (via
`scripts/prepare-build-keyring.sh`) and passes it to `mkarchiso -C`, then
cleans it up on exit. It starts from a clean `WORK_DIR`; any previous build
tree in that path is removed first. This avoids stale `mkarchiso` run markers
or files from an earlier build. Builds do **not** need `sudo` or the maintainer
private signing key: when invoked as a normal user, `mkarchiso` uses an
unprivileged user namespace through `unshare`, and `scripts/build-iso.sh` uses
the same mapping when cleaning up files owned by subordinate UIDs.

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

1. Copies the live-only `iso/airootfs/` overlay into the new root filesystem.
2. Installs packages from the selected list with `pacstrap`, verifying Arch
   and `[lithos]` database/package signatures against the disposable build-only
   keyring (Arch + public Lithos key; no production private key needed).
3. Runs `iso/airootfs/root/customize_airootfs.sh` inside the chroot to:
   - seed live identity from package-provided `/usr/share/lithos/os-release`
     while preserving mkarchiso's `IMAGE_ID`/`IMAGE_VERSION` lines, set locale,
     and install the live pacman configuration (`[lithos]` include)
   - restore the live-only Plymouth configuration and keep the live-only SDDM
     config/`theme.conf.user` overlays alongside package defaults
   - copy package-provided `/usr/share/lithos/skel/` into user skeleton/home
   - build initramfs images with Plymouth and archiso hooks
   - create and configure the live `lithos` user and passwordless-wheel sudo rule
   - enable SDDM, NetworkManager, Bluetooth, power profiles, resolved, timesyncd,
     and live pacman keyring initialization (`archlinux` + `lithos`)
   - try to add the Flathub Flatpak remote (best effort; requires network)
4. Builds the SquashFS image and BIOS Syslinux / UEFI GRUB boot files.
5. Creates the hybrid ISO with `xorriso`.

## Static checks

```bash
make check          # shell/Python AST/installer YAML/PKGBUILD/GRUB/QML/version-sync checks, package lists, symlink isolation, sig policy/[lithos] wiring, optional shellcheck/namcap/pytest
make test-unit      # offline lithpkg, hooks, keyring, repo-build, publish-check, and installer core/verifier/wrapper tests (requires pytest / python-pytest)
make check-packages # verify every non-local package list entry exists in the Arch repos
```

`make check` validates every `packages/*/PKGBUILD` with `bash -n` and
`makepkg --printsrcinfo`, fails if a committed `.SRCINFO` is stale, parses all
Python ASTs under `tools/`, `installer/`, and `tests/`, validates the installer
YAML descriptors when PyYAML is available, and checks distro version sync. It
skips `ruff`, `namcap`, `shellcheck`, `grub-script-check`, `qmllint`, YAML
parsing, or the pytest unit tests if those optional tools are not installed
(install `ruff`, `namcap`, `shellcheck`, `python-pytest`, and `python-yaml` to
run them locally; CI runs `make check` and `make test-unit` explicitly).
Because `makepkg` refuses to run as root, CI runs the Makefile checks as an
unprivileged user. `make check-packages` needs a synced host pacman database
(`sudo pacman -Sy` if it is stale or missing).

The automated headless smoke test in `scripts/qemu-smoke.sh` needs an ISO built
with `console=ttyS0`; see [Testing in QEMU](testing.md#automated-serial-smoke-test).

## Cleaning

```bash
make clean
```

This removes `$(WORK_DIR)`, the repository `build/` directory, and `$(OUT_DIR)`
without `sudo`. Files created by an unprivileged `mkarchiso` run may be owned by
subordinate UIDs, so `make clean` removes them inside
`unshare --map-auto --map-root-user` when user namespaces are available. If
the work or output directory was created by a root build, remove it yourself or
choose another path.

## Documentation

- [Phase 1C switchover checklist and evidence](PHASE1C_CHECKLIST.md)
- [Phase 2 installer design and Phase 2A foundation status](INSTALLER_DESIGN.md)
- [Calamares packaging plan (Phase 2A prerequisite/Phase 2B gates)](CALAMARES_PACKAGING.md)
- [Live environment and package management](live-environment.md)
- [Testing in QEMU](testing.md)
