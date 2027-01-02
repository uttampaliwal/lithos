# Lithos Packages

PKGBUILDs for the signed `[lithos]` pacman repository. The repository contains
eleven local package source directories. The nine Phase 1C packages are
published and both ISO variants install them from the signed GitHub Releases
repository at
`https://github.com/uttampaliwal/lithos/releases/download/repo-x86_64`. The
two Phase 2B-1 packages (`lithos-calamares` and
`lithos-calamares-config`) are implemented in-tree but are **pre-publication**:
they are not yet in the ISO package lists and have not been clean-chroot
built/signed/published. Phase 1C flipped canonical installed-system assets
into `packages/`, leaving `iso/airootfs/` strictly live-only. The signed
repository was refreshed on
2026-12-29 with the combined Phase 1C + Riven Crest `0.2.0-2` release train
(22 assets: six `0.2.0-2` packages + three unchanged baseline packages +
metadata/signatures); both minimal and full serial ISOs passed the 22-check
QEMU BIOS/UEFI smoke tests, including no failed systemd units and live
`pacman -Syu` syncing `[lithos]`. Offline key-custody verification, full
Plasma-login/manual visual checks, and archive-level `namcap` follow-ups
remain pending. See [docs/PHASE1C_CHECKLIST.md](../docs/PHASE1C_CHECKLIST.md).

| Package | Version | Installed paths |
|---------|---------|-----------------|
| `lithpkg` | `1.0.0-1` | `/usr/bin/lithpkg` |
| `lithos-calamares` | `3.3.14-1` (pre-publication) | Upstream Calamares runtime under `/usr/bin`, `/usr/lib/calamares`, `/usr/lib/calamares/modules`, `/usr/share/calamares`, Polkit policy, icons, and development CMake files; upstream sample configs are not installed |
| `lithos-calamares-config` | `0.2.0-1` (pre-publication) | `/usr/share/calamares/settings.conf`, `/usr/share/calamares/modules/{users,removeuser}.conf`, `/usr/share/calamares/branding/lithos/`, `/usr/lib/calamares/modules/lithos_{postinstall,verify}/`, `/usr/lib/lithos-calamares/lithos_installer/`, `/usr/bin/lithos-{postinstall,verify}` |
| `lithos-branding` | `0.2.0-2` (in-tree `0.2.0-3`) | `/usr/share/lithos/{os-release,branding.json}`, `/usr/share/wallpapers/lithos/`, `/usr/share/libalpm/hooks/lithos-os-release.hook`, `/usr/share/libalpm/scripts/lithos-os-release` |
| `lithos-skel` | `0.2.0-2` | `/usr/share/lithos/skel/` |
| `lithos-sddm-theme` | `0.2.0-2` | `/usr/share/sddm/themes/lithos/` |
| `lithos-plymouth-theme` | `0.2.0-2` | `/usr/share/plymouth/themes/lithos/`, `/usr/lib/initcpio/install/lithos-plymouth-theme` (trigger-only hook) |
| `lithos-desktop-kde` | `0.2.0-2` | `/usr/share/plasma/look-and-feel/org.lithos.desktop/` |
| `lithos-hooks` | `0.2.0-1` | `/usr/share/libalpm/hooks/80-lithos-plymouth-theme.hook`, `/usr/share/libalpm/hooks/95-lithos-systemd-boot.hook`, `/usr/share/libalpm/scripts/lithos-{plymouth-theme,systemd-boot}` |
| `lithos-mirrorlist` | `0.2.0-2` | `/etc/pacman.d/lithos-mirrorlist` (active HTTPS GitHub Releases mirror, `backup`) |
| `lithos-keyring` | `0.2.0-1` | `/usr/share/pacman/keyrings/{lithos.gpg,lithos-trusted,lithos-revoked}` plus guarded `pacman-key --populate lithos` install scriptlet |

The signed repository still serves `lithos-branding 0.2.0-2`; the in-tree
`0.2.0-3` bump adds the missing `hicolor-icon-theme` runtime dependency and is
pending clean-chroot rebuild, signing, and publication.

## Source layout and single source of truth

- Shared installed-system assets are canonical regular files inside their
  owning package directories: branding/wallpapers in `packages/lithos-branding/`,
  dotfiles in `packages/lithos-skel/`, SDDM assets in
  `packages/lithos-sddm-theme/`, Plymouth assets in
  `packages/lithos-plymouth-theme/`, and Look-and-Feel files in
  `packages/lithos-desktop-kde/`. There are no duplicate copies under
  `iso/airootfs/`.
- Package source symlinks are limited to two reviewed cases.
  `packages/lithpkg/lithpkg.py` points at the canonical
  `tools/lithpkg/lithpkg.py`, and top-level files in
  `packages/lithos-calamares-config/` point at the canonical
  `installer/calamares/` tree. `make check` validates every target and rejects
  any other package symlink. `scripts/repo-build.sh` uses `cp -RL` while
  staging so clean-chroot builds see regular files. The config package owns the
  Calamares `branding.desc`; `lithos-branding` owns the image files and the
  Calamares branding-path symlinks to those files, avoiding duplicated binary
  artwork while keeping symlink targets resolvable within one package archive.
- `iso/airootfs/` contains only live-only files: live credentials/sudoers,
  archiso mkinitcpio hooks, live pacman configuration/mirrorlist and hook,
  `pacman-init.service` with its tmpfs keyring mount, live Plymouth/SDDM
  configuration, live-only SDDM `theme.conf.user` credential hint, live
  provisioning in `customize_airootfs.sh`, and the `lithos-install` launcher.
- The SDDM package defaults `showLiveHint=false`; only live-only
  `iso/airootfs/usr/share/sddm/themes/lithos/theme.conf.user` enables the live
  credential hint and subtitle, and it is never shipped by the package.
- `lithos-hooks` is self-contained (hook definitions plus guarded scripts for
  Plymouth theme selection and systemd-boot ESP refresh); it intentionally does
  not duplicate upstream `mkinitcpio`, `snap-pac`, or GRUB package hooks. The
  priority-80 Plymouth hook only writes the theme selection;
  `lithos-plymouth-theme` ships a trigger-only
  `/usr/lib/initcpio/install/lithos-plymouth-theme` file so upstream
  `90-mkinitcpio-install.hook` rebuilds the initramfs once after selection.
- `lithos-mirrorlist` ships an active HTTPS `Server` line for the flat GitHub
  Releases repository (`repo-x86_64` tag). GitHub Releases does not support
  nested `/$repo/os/$arch` paths or symlinks, so published metadata must be
  regular-file copies; see `lithos-mirrorlist/README.md`.
- `lithos-keyring` is self-contained: it ships the public key export
  (`lithos.gpg`), master-fingerprint ownertrust (`lithos-trusted`), initially
  empty revoked list (`lithos-revoked`), guarded install scriptlet, and
  `.SRCINFO`. Private key exports, passphrases, and revocation certificates are
  never committed; the offline key ceremony, rotation, and revocation policy
  are documented in `lithos-keyring/README.md`.

## Building and validation

```bash
# Inspect dependency-ordered plan and clean-chroot -I arguments without building
scripts/repo-build.sh --dry-run

# Quick unsigned local build into build/repo/x86_64/ (makepkg --nodeps --noconfirm)
make repo-build REPO_ARGS=--local

# Clean-chroot build (requires devtools + sudo; injects local dependency archives with -I)
make repo-build

# Validate all PKGBUILDs, symlink isolation, package lists, and pacman policy
make check

# Verify non-local packages exist in official Arch repositories
make check-packages

# Regenerate .SRCINFO files after intentional PKGBUILD changes
scripts/repo-build.sh --local --srcinfo

# Full local smoke: build all packages, sign with a throwaway temp GPG key,
# stage with cp -L, and run repo-publish-check.sh (key discarded on exit).
# On a minimal host/CI container that lacks the large Calamares C++ build
# dependency stack, explicitly skip only that heavy package:
scripts/package-smoke.sh
scripts/package-smoke.sh --skip lithos-calamares
```

The required CI package-smoke job uses
`scripts/package-smoke.sh --skip lithos-calamares`; the heavy Calamares package
is validated by its authoritative clean-chroot build on the Arch signing host.
The config package is still smoke-built locally because it is architecture-
independent and its `--local` package function does not require the Calamares
build dependencies.

Local `--local` builds skip dependency checks/installation so they work without
sudo on a regular development host. Clean-chroot builds are authoritative for
dependency validation: `scripts/repo-build.sh` topologically sorts `packages/*`
from `makepkg --printsrcinfo`, resolves local `lithos-*`/`lithpkg*` dependency
edges, fails clearly on cycles or missing local packages, and passes verified
local dependency archives into the disposable chroot copy with
`extra-x86_64-build -- -I <absolute-archive> ...`. This behavior is covered
offline by `tests/unit/test_repo_build.py` and `--dry-run`; the maintainer
completed the signed clean-chroot baseline all-nine build and the refreshed
six-package `0.2.0-2` rebuild on 2026-12-29 (see
[docs/PHASE1C_CHECKLIST.md](../docs/PHASE1C_CHECKLIST.md#2-repo-aware-clean-chroot-builds-scriptsrepo-buildsh)).
The archive-level `namcap` finding (`lithos-branding` missing
`hicolor-icon-theme`) is fixed in-tree by adding the dependency and bumping
`pkgrel=3` with regenerated `.SRCINFO`; the rebuilt archive still requires a
clean-chroot rebuild/signing/republish and archive-level `namcap` re-check
(recorded in the checklist).

`make check` runs `ruff check` and `ruff format --check` on `tools/`,
`installer/`, and `tests/` when ruff is installed, parses Python ASTs and
installer YAML descriptors (when PyYAML is installed), validates every
`packages/*/PKGBUILD` with `bash -n`, `makepkg --printsrcinfo` (and fails if
`.SRCINFO` is stale), runs `namcap PKGBUILD` when installed, checks
package-list completeness and duplicates (with an explicit pre-publication
exclusion for the two Calamares packages), package-symlink isolation and
canonical target resolution, pacman signature policy and `[lithos]` wiring,
and distro version sync across
`Makefile`, `iso/profiledef.sh`,
`iso/airootfs/usr/share/sddm/themes/lithos/theme.conf.user`,
`packages/lithos-branding/os-release`,
`packages/lithos-branding/branding.json`, and
`packages/lithos-branding/PKGBUILD`.

`scripts/repo-build.sh` is unsigned by default and prints an explicit
local-development-only warning. Set `LITHOS_GPG_KEY` to a GPG key ID or
fingerprint to sign package archives and the database with `repo-add -s -v`.
No production signing key is stored in this repository.

Before publishing a signed repository (for example to GitHub Releases),
dereference the `repo-add` symlinks into a staging directory and run
`scripts/repo-publish-check.sh --repo-dir <staging-dir> --gpg-key <expected-fingerprint>`
(or set `LITHOS_GPG_KEY`). It verifies real regular files for
`lithos.db`/`lithos.files` and their `.sig` files, pins all GPG signatures to
the expected signer fingerprint, rejects raw `lithos.db.tar.*` duplicates,
checks bidirectional `lithos.db` <-> package archive consistency, and enforces
the GitHub Releases `< 2 GiB` per-asset limit from ADR-0013. See
[docs/building.md](../docs/building.md#repository-publication-preflight-phase-1c).

The signed GitHub Releases tag `repo-x86_64` was refreshed on 2026-12-29
(pinned master fingerprint `A47983A166F45DCE40B4F1023275A3B627D50F47`). The
combined Phase 1C + Riven Crest release train updates `lithos-mirrorlist` to
`0.2.0-2` and bumps the five rebranded packages (`lithos-branding`,
`lithos-skel`, `lithos-sddm-theme`, `lithos-plymouth-theme`,
`lithos-desktop-kde`) to `0.2.0-2`, retaining `lithos-hooks 0.2.0-1`,
`lithos-keyring 0.2.0-1`, and `lithpkg 1.0.0-1`. The maintainer completed the
signed clean-chroot rebuild, fresh `lithos.db`/`lithos.files`, publication
preflight (`11 assets and 11 signatures validated`), safe-order upload,
remote byte/signature/DB verification, and removal of the 12 obsolete
`0.2.0-1` assets; the release contains exactly 22 assets. Both the minimal
and full serial ISOs built against it and passed the 22-check QEMU BIOS/UEFI
smoke tests, including no failed systemd units and live `pacman -Syu`.

## File-ownership rules

- `lithos-branding` never packages `/usr/lib/os-release` or `/etc/os-release`
  (owned by `filesystem`); its pacman hook atomically refreshes
  `/usr/lib/os-release` from `/usr/share/lithos/os-release`. On the live ISO,
  `mkarchiso` appends `IMAGE_ID`/`IMAGE_VERSION` first and
  `customize_airootfs.sh` then seeds the package-owned base file while
  preserving those image metadata lines.
- `lithos-skel` never packages `/etc/skel/.bashrc` (owned by `bash`) or
  `/etc/skel/` itself; live/installer deployment copies from
  `/usr/share/lithos/skel/`.
- `lithpkg` installs to `/usr/bin/lithpkg`, not `/usr/local/bin/lithpkg`.
- `lithos-calamares` owns the upstream Calamares runtime paths and conflicts
  with the unpackaged AUR `calamares` name; `lithos-calamares-config` owns only
  Lithos settings/branding/custom-module paths and never owns live-only
  `/etc/sudoers.d/lithos`, live user state, or archiso keyring units.
- `lithos-calamares-config` installs the pure installer core under
  `/usr/lib/lithos-calamares/lithos_installer/`, not as an extra Calamares
  module directory without `module.desc`; standalone commands are
  `/usr/bin/lithos-postinstall` and `/usr/bin/lithos-verify`.
- `lithos-sddm-theme` never owns `/etc/sddm.conf`, `/etc/sddm.conf.d/`, or
  `theme.conf.user`; select it with a `/etc/sddm.conf.d/` drop-in or installer
  configuration.
- `lithos-plymouth-theme` never owns `/etc/plymouth/plymouthd.conf` (owned by
  `plymouth`); activate it with `plymouth-set-default-theme -R lithos` or
  installer/hook configuration. `lithos-hooks` provides the guarded priority-80
  theme-selection hook (without `-R`) and leaves explicit non-Lithos user theme
  selections untouched; the theme package's trigger-only
  `/usr/lib/initcpio/install/lithos-plymouth-theme` file lets upstream mkinitcpio
  rebuild the initramfs once after selection.
- `lithos-hooks` never owns `/etc/plymouth/plymouthd.conf`,
  `/etc/mkinitcpio.d/*.preset`, bootloader files, or EFI variables; its scripts
  only call guarded optional tools and never install a bootloader implicitly.
- `lithos-desktop-kde` ships only the Look-and-Feel assets and meta
  dependencies; it owns no `/etc` configuration or shared dotfiles.
- `lithos-mirrorlist` owns only `/etc/pacman.d/lithos-mirrorlist` (not
  `/etc/pacman.d/mirrorlist`); it is registered in `backup` and contains only
  HTTPS `Server` entries.
- `lithos-keyring` owns only `/usr/share/pacman/keyrings/lithos.gpg`,
  `lithos-trusted`, and `lithos-revoked`; its install scriptlet only populates
  the local pacman keyring after `pacman-key` has been initialized and never
  ships private key material.

## Phase 1C status

The authoritative evidence checklist is
[docs/PHASE1C_CHECKLIST.md](../docs/PHASE1C_CHECKLIST.md). The canonical-source
flip, live-only `iso/airootfs/` allowlist, `[lithos]` wiring in build/live
pacman configs, active mirrorlist source, disposable build-only keyring helper,
22-asset refreshed `repo-x86_64` release, and minimal/full ISO QEMU BIOS/UEFI
smoke verification (22 checks each, including no failed systemd units and live
`pacman -Syu`) are complete. Still pending:

- maintainer verification of offline secret-key/revocation backup custody;
- full Plasma login and manual GRUB/Plymouth visual checks;
- standalone single-package clean-chroot invocation record and archive-level
  `namcap` follow-up (`lithos-branding` `hicolor-icon-theme` dependency is
  fixed in-tree as `pkgrel=3`, pending clean-chroot rebuild/signing/republish
  and archive-level re-check);
- external ISO mirror/object-storage plan (GitHub Releases 2 GiB asset cap),
  remaining Phase 1 packages, production automation, and `configs/` shared
  templates (Phase 2+); Phase 2A installer foundation sources live under
  `installer/calamares/`, and Phase 2B-1 adds the two pre-publication
  Calamares package sources described above. Clean-chroot build/sign/publish,
  ISO wiring, launcher/polkit integration, and QEMU install verification remain
  Phase 2B-2 (see
  [docs/CALAMARES_PACKAGING.md](../docs/CALAMARES_PACKAGING.md)).
