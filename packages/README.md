# Lithos Packages

PKGBUILDs for the future signed `[lithos]` repository. Phase 1 Batch 1A/1B plus
Phase 1C prep provides nine buildable packages (including `lithos-hooks` and
the public `lithos-keyring`); the ISO still uses loose `iso/airootfs/` files
until the Phase 1C switchover. See
[docs/PHASE1C_CHECKLIST.md](../docs/PHASE1C_CHECKLIST.md) for the canonical-source
flip, repo-aware clean-chroot build, and `[lithos]` ISO wiring checklists.

| Package | Version | Installed paths |
|---------|---------|-----------------|
| `lithpkg` | `1.0.0-1` | `/usr/bin/lithpkg` |
| `lithos-branding` | `0.2.0-1` | `/usr/share/lithos/{os-release,branding.json}`, `/usr/share/wallpapers/lithos/`, `/usr/share/libalpm/hooks/lithos-os-release.hook`, `/usr/share/libalpm/scripts/lithos-os-release` |
| `lithos-skel` | `0.2.0-1` | `/usr/share/lithos/skel/` |
| `lithos-sddm-theme` | `0.2.0-1` | `/usr/share/sddm/themes/lithos/` |
| `lithos-plymouth-theme` | `0.2.0-1` | `/usr/share/plymouth/themes/lithos/`, `/usr/lib/initcpio/install/lithos-plymouth-theme` (trigger-only hook) |
| `lithos-desktop-kde` | `0.2.0-1` | `/usr/share/plasma/look-and-feel/org.lithos.desktop/` |
| `lithos-hooks` | `0.2.0-1` | `/usr/share/libalpm/hooks/80-lithos-plymouth-theme.hook`, `/usr/share/libalpm/hooks/95-lithos-systemd-boot.hook`, `/usr/share/libalpm/scripts/lithos-{plymouth-theme,systemd-boot}` |
| `lithos-mirrorlist` | `0.2.0-1` | `/etc/pacman.d/lithos-mirrorlist` (placeholder, `backup`) |
| `lithos-keyring` | `0.2.0-1` | `/usr/share/pacman/keyrings/{lithos.gpg,lithos-trusted,lithos-revoked}` plus guarded `pacman-key --populate lithos` install scriptlet |

## Source layout and single source of truth

- `packages/lithpkg/lithpkg.py` is a symlink to `tools/lithpkg/lithpkg.py`.
  The live ISO mirror at `iso/airootfs/usr/local/bin/lithpkg` is intentionally
  still present and byte-identical (verified by `make check`) until Phase 1C
  installs the package from `[lithos]`.
- `packages/lithos-branding/` ships its own `os-release`, `branding.json`,
  hook, and helper script; its wallpaper and metadata files are symlinks to the
  canonical `iso/airootfs/usr/share/wallpapers/lithos/` assets.
- `packages/lithos-skel/` uses package-local symlinks to the canonical dotfiles
  under `iso/airootfs/usr/share/lithos/skel/`.
- `packages/lithos-sddm-theme/`, `packages/lithos-plymouth-theme/`, and
  `packages/lithos-desktop-kde/` use package-local symlinks to the canonical
  theme/Look-and-Feel assets under `iso/airootfs/usr/share/`. The SDDM package
  defaults `showLiveHint=false`; the live-only
  `iso/airootfs/usr/share/sddm/themes/lithos/theme.conf.user` enables the live
  credential hint and is **not** shipped by the package.
- `packages/lithos-hooks/` is self-contained (hook definitions plus guarded
  scripts for Plymouth theme selection and systemd-boot ESP refresh); it
  intentionally does not duplicate upstream `mkinitcpio`, `snap-pac`, or GRUB
  package hooks. The priority-80 Plymouth hook only writes the theme selection;
  `lithos-plymouth-theme` ships a trigger-only
  `/usr/lib/initcpio/install/lithos-plymouth-theme` file so upstream
  `90-mkinitcpio-install.hook` rebuilds the initramfs once after selection.
- `packages/lithos-mirrorlist/lithos-mirrorlist` is a placeholder with no
  active `Server` lines until Phase 1C provides real HTTPS mirror hosting.
- `packages/lithos-keyring/` is self-contained: it ships the public key export
  (`lithos.gpg`), master-fingerprint ownertrust (`lithos-trusted`), initially
  empty revoked list (`lithos-revoked`), guarded install scriptlet, and
  `.SRCINFO`. Private key exports, passphrases, and revocation certificates are
  never committed; the offline key ceremony, rotation, and revocation policy
  are documented in `lithos-keyring/README.md`.

`scripts/repo-build.sh` copies each package directory into a staging tree with
`cp -RL`, dereferencing symlinks so local `makepkg` and clean-chroot
`extra-x86_64-build` runs see real source files. Do not duplicate file contents
inside `packages/`; edit the canonical source instead. During the Phase 1C
switchover, flip the canonical direction for shared installed-system assets
(move them into `packages/` or `configs/`) so `iso/airootfs/` becomes strictly
live-only.

## Building and validation

```bash
# Inspect dependency-ordered plan and clean-chroot -I arguments without building
scripts/repo-build.sh --dry-run

# Quick unsigned local build into build/repo/x86_64/ (makepkg --nodeps --noconfirm)
make repo-build REPO_ARGS=--local

# Clean-chroot build (requires devtools + sudo; injects local dependency archives with -I)
make repo-build

# Validate all PKGBUILDs without modifying .SRCINFO
make check

# Regenerate .SRCINFO files after intentional PKGBUILD changes
scripts/repo-build.sh --local --srcinfo

# Full local smoke: build all packages, sign with a throwaway temp GPG key,
# stage with cp -L, and run repo-publish-check.sh (key discarded on exit)
scripts/package-smoke.sh
```

Local `--local` builds skip dependency checks/installation so they work without
sudo on a regular development host. Clean-chroot builds are authoritative for
dependency validation: `scripts/repo-build.sh` topologically sorts `packages/*`
from `makepkg --printsrcinfo`, resolves local `lithos-*`/`lithpkg*` dependency
edges, fails clearly on cycles or missing local packages, and passes verified
local dependency archives into the disposable chroot copy with
`extra-x86_64-build -- -I <absolute-archive> ...`. This behavior is covered
offline by `tests/unit/test_repo_build.py` and `--dry-run`; real devtools
execution remains pending on a host with working sudo/devtools chroot access
(see [docs/PHASE1C_CHECKLIST.md](../docs/PHASE1C_CHECKLIST.md#2-repo-aware-clean-chroot-builds-scriptsrepo-buildsh)).

`make check` runs `ruff check` and `ruff format --check` on `tools/` and
`tests/` when ruff is installed, validates every `packages/*/PKGBUILD` with
`bash -n`, `makepkg --printsrcinfo` (and fails if `.SRCINFO` is stale), runs
`namcap PKGBUILD` when installed, and verifies distro version sync across
`Makefile`, `iso/profiledef.sh`,
`iso/airootfs/root/customize_airootfs.sh`,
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

## File-ownership rules

- `lithos-branding` never packages `/usr/lib/os-release` or `/etc/os-release`
  (owned by `filesystem`); its pacman hook atomically refreshes
  `/usr/lib/os-release` from `/usr/share/lithos/os-release`.
- `lithos-skel` never packages `/etc/skel/.bashrc` (owned by `bash`) or
  `/etc/skel/` itself; live/installer deployment copies from
  `/usr/share/lithos/skel/`.
- `lithpkg` installs to `/usr/bin/lithpkg`, not `/usr/local/bin/lithpkg`.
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
  `/etc/pacman.d/mirrorlist`); it is registered in `backup` and contains no
  active mirrors yet.
- `lithos-keyring` owns only `/usr/share/pacman/keyrings/lithos.gpg`,
  `lithos-trusted`, and `lithos-revoked`; its install scriptlet only populates
  the local pacman keyring after `pacman-key` has been initialized and never
  ships private key material.

## Phase 1C checklists

The complete, evidence-based checklists are in
[docs/PHASE1C_CHECKLIST.md](../docs/PHASE1C_CHECKLIST.md): canonical-source
flip (section 1), repo-aware clean-chroot builds (section 2), and `[lithos]`
ISO wiring/verification (section 3).

### Canonical-source flip summary

The current package-local symlinks intentionally point at canonical files under
`iso/airootfs/` while the ISO still ships the loose overlay. Phase 1C must
reverse that direction when the ISO begins installing from `[lithos]`:

- [ ] Move canonical shared installed-system assets into each package directory
      (SDDM theme files into `packages/lithos-sddm-theme/` excluding
      `theme.conf.user`, Plymouth assets into `packages/lithos-plymouth-theme/`,
      Look-and-Feel into `packages/lithos-desktop-kde/`, branding/wallpapers
      into `packages/lithos-branding/`, and shared skel dotfiles into
      `packages/lithos-skel/`). Shared non-live base templates belong under
      `configs/` with package symlinks; do not leave duplicate copies in
      `iso/airootfs/`.
- [ ] Delete the copied shared assets from `iso/airootfs/usr/share/` and remove
      package-local symlinks back into `iso/airootfs/`; update PKGBUILD
      `source=()`/`sha256sums=()` and README source-layout notes.
- [ ] Keep only live-only files under `iso/airootfs/`: live sudoers/credentials,
      `pacman-init` and its keyring mount, archiso mkinitcpio hooks, live
      `/etc/sddm.conf` and `theme.conf.user`, live `/etc/plymouth/plymouthd.conf`
      selection, and live provisioning in `customize_airootfs.sh`.
- [ ] Delete `iso/airootfs/usr/local/bin/lithpkg`; install `lithpkg` from
      `[lithos]` as `/usr/bin/lithpkg`, update `Makefile` checks,
      `profiledef.sh` permissions, and docs.
- [ ] Add the `[lithos]` section to `iso/pacman.conf` and the live pacman
      config with `SigLevel = Required DatabaseOptional`, `lithos-keyring`, and
      real HTTPS mirror entries once production signing/hosting exists.
- [ ] Verify with `find packages -type l`, package archive listings (no
      live-only artifacts), `make check`, `make test-unit`,
      `scripts/repo-build.sh --local`, and `namcap`; record clean-chroot and
      QEMU verification per the detailed checklist.

## Still pending for Phase 1

- maintainer verification of the offline backup of the release secret key and
  revocation certificate; remaining Phase 1 packages
- production signing workflow, `[lithos]` repository hosting, and real HTTPS
  mirror entries in `lithos-mirrorlist`
- Phase 1C ISO switch and canonical-source flip per
  [docs/PHASE1C_CHECKLIST.md](../docs/PHASE1C_CHECKLIST.md)
- clean-chroot builds (including repo-aware chroot handling for local
  `lithos-*` dependencies) and QEMU BIOS/UEFI verification of the switched ISO
- `lithos-hooks` is implemented as a local package with unit tests and local
  build validation; repo-aware clean-chroot planning is implemented and
  unit-tested. `scripts/package-smoke.sh` verifies local `--local` builds,
  throwaway-key signing, flat staging, and publication preflight in CI, while
  real `extra-x86_64-build` clean-chroot verification remains host-pending per
  the same Phase 1C checklist
