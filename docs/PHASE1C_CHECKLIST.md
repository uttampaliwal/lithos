# Phase 1C Switchover Checklist

**Status: Planned — not started (Phase 1C prep in progress).** Phase 1C prep
has added the local `packages/lithos-hooks` and `packages/lithos-keyring`
packages and their tests, plus dependency-ordered, repo-aware clean-chroot
planning in `scripts/repo-build.sh` with offline `--dry-run`/unit coverage. The ISO still
consumes only official Arch repositories and still ships loose shared files
under `iso/airootfs/`. Do not check off an item until the listed command or
test passes and record the evidence in the PR.

Nothing in Phase 1C may weaken pacman signature verification: remote
repositories must use `SigLevel = Required DatabaseOptional`, live/installed
configs must never contain `TrustAll` or `SigLevel = Never`, and production
private keys must never be committed. Do not start Phase 2 Calamares work
until all three checklists below and the Phase 1 exit gate are complete.

## 0. Preconditions

- [ ] The maintainer has provided the offline-generated Lithos **public** key
      (`lithos.gpg`), master/signing fingerprints, and revocation policy per
      `packages/lithos-keyring/README.md`; no private key or passphrase is in
      the repository.
      - Progress (2026-12-28): maintainer supplied the public export
        `lithos.gpg`, master fingerprint
        `A47983A166F45DCE40B4F1023275A3B627D50F47`, signing subkey fingerprint
        `B844C3EE96D7A210443B48417F863EF91417BE21`, and initial empty
        revocation list policy; no private key material is in the repository.
        Offline-generation/environment and secure offline backup/custody
        verification remain pending before production signing.
- [x] `packages/lithos-keyring/` has a real PKGBUILD, `.SRCINFO`,
      `lithos.gpg`, `lithos-trusted`, `lithos-revoked`, and install scriptlet;
      `pacman-key --populate lithos` succeeds in a disposable test root and
      `.SRCINFO` passes `make check`. (Verified: `make check` and
      `make test-unit` pass; local `repo-build.sh --local` archive contains
      only `/usr/share/pacman/keyrings/{lithos.gpg,lithos-trusted,lithos-revoked}`
      plus `.INSTALL`; disposable `unshare -r` keyring test populated the key
      and pinned ownertrust; unit coverage in
      `tests/unit/test_lithos_keyring.py`.)
- [ ] Real HTTPS hosting for repository metadata/packages exists and its URL
      shape matches the published files (GitHub Releases flat filenames per
      ADR-0013, or a nested mirror layout). No placeholder URL, HTTP-only
      mirror, or local `file://` path is committed to production config.
- [ ] `packages/lithos-mirrorlist/lithos-mirrorlist` contains real active
      HTTPS `Server` lines for the hosting layout, remains in `backup=()`,
      and rebuilds cleanly.
- [ ] A full signed build passes `scripts/repo-build.sh --clean-chroot` and
      `scripts/repo-publish-check.sh --repo-dir <flat-staging> --gpg-key
      <fingerprint>` using a staging directory of real regular files (`cp -L`).
      The staging directory has no symlinks, no raw `lithos.db.tar.*` /
      `lithos.files.tar.*` duplicates, no orphaned/missing signatures, and no
      asset `>= 2 GiB`.
      - Progress (2026-12-28): `scripts/package-smoke.sh` and CI cover the
        `--local` build, throwaway-key signing (temporary `GNUPGHOME`,
        discarded), `cp -L` flat staging, and pinned
        `repo-publish-check.sh` preflight. The authoritative
        `--clean-chroot` signed build remains pending a host with working
        sudo/devtools chroot access.
- [ ] The real signing subkey is available only to the signing workflow; build
      and verification environments need only the public key.

## 1. Canonical-source flip (`iso/airootfs/` becomes live-only)

Goal: installed-system assets have one canonical copy under `packages/` (or
shared non-live templates under `configs/`), and the ISO gets them by
installing `[lithos]` packages instead of overlaying duplicate files.

### Inventory and ownership

- [ ] Run and classify the current duplicates:

  ```bash
  find packages -type l -printf '%p -> %l\n' | sort
  find iso/airootfs/usr/share -type f -o -type l | sort
  find iso/airootfs -mindepth 1 \( -type f -o -type l \) -printf '%p\n' | sort
  ```

- [ ] Move the canonical installed-system files with `git mv` into their
      owning package directories (updating `PKGBUILD` `source=()` names,
      install paths, and `sha256sums=()`):
  - `iso/airootfs/usr/share/lithos/skel/` → `packages/lithos-skel/` (installed
    at `/usr/share/lithos/skel/`)
  - `iso/airootfs/usr/share/sddm/themes/lithos/` → `packages/lithos-sddm-theme/`
    **except** live-only `theme.conf.user`
  - `iso/airootfs/usr/share/plymouth/themes/lithos/` →
    `packages/lithos-plymouth-theme/`
  - `iso/airootfs/usr/share/plasma/look-and-feel/org.lithos.desktop/` →
    `packages/lithos-desktop-kde/`
  - `iso/airootfs/usr/share/wallpapers/lithos/` → `packages/lithos-branding/`
  - Shared non-live base templates needed by multiple consumers →
    `configs/` with package-local symlinks; keep genuinely live-only
    provisioning templates in `iso/airootfs/` and document why each remains.
- [ ] Remove package-local symlinks that point back into `iso/airootfs/`; keep
      only intentional symlinks to canonical `tools/`/`configs/` files (for
      example `packages/lithpkg/lithpkg.py -> ../../tools/lithpkg/lithpkg.py`)
      and make sure `scripts/repo-build.sh` still dereferences them in staging.
- [ ] Delete the now-package-owned shared files from
      `iso/airootfs/usr/share/`. Retain only live-only overlays:
      - `/etc/sudoers.d/lithos` and live credentials in
        `customize_airootfs.sh`
      - `/etc/systemd/system/pacman-init.service` and
        `etc-pacman.d-gnupg.mount`
      - `/etc/mkinitcpio.conf.d/archiso.conf` (archiso hooks)
      - live `/etc/sddm.conf` and
        `/usr/share/sddm/themes/lithos/theme.conf.user` (live hint/subtitle)
      - live `/etc/plymouth/plymouthd.conf` selection
      - live `/etc/pacman.d/mirrorlist`, live provisioning
        `usr/share/lithos/config/pacman.conf` (if kept live-specific), the
        live mirrorlist hook, `root/customize_airootfs.sh`, and the live
        `lithos-install` launcher until Phase 2 replaces it
- [ ] Delete `iso/airootfs/usr/local/bin/lithpkg`; keep
      `tools/lithpkg/lithpkg.py` as the single canonical implementation and let
      the `lithpkg` package install `/usr/bin/lithpkg`.
- [ ] Update `Makefile` static checks: remove the live `lithpkg` byte-identical
      `cmp` check, the `iso/airootfs/usr/local/bin/lithpkg` Python AST check,
      and any `iso` path assumptions; keep version-sync checks working with
      whatever live-only `theme.conf.user` path remains.
- [ ] Update `iso/profiledef.sh` `file_permissions` (remove
      `/usr/local/bin/lithpkg`; keep live-only sensitive entries) and
      `customize_airootfs.sh` so it no longer copies removed loose trees
      except through installed package paths such as
      `/usr/share/lithos/skel/`.
- [ ] Update `packages/README.md`, `README.md`, `AGENTS.md`,
      `docs/ARCHITECTURE.md`, `docs/building.md`, and
      `docs/live-environment.md` to describe the new canonical layout and
      remove stale "package-local symlinks to `iso/airootfs/`" statements.

### Verification

- [ ] `find packages -type l` shows only intentional links to `tools/` or
      `configs/`; no package source points into `iso/airootfs/`.
- [ ] Package archives contain the expected installed paths and **never**
      contain live-only artifacts. Extract/list archives with `bsdtar -tf`
      and confirm no `sudoers.d/lithos`, `theme.conf.user`, live user/password,
      `pacman-init.service`, or `etc-pacman.d-gnupg.mount`.
- [ ] `find iso/airootfs` matches the documented live-only allowlist; every
      shared branding/theme/skel/tool asset is absent from `iso/airootfs/`.
- [ ] `make check`, `make test-unit`, `scripts/repo-build.sh --local`, and
      `namcap` on every built archive pass.
- [ ] `packages/lithos-plymouth-theme` and `lithos-sddm-theme` package builds
      still exclude `/etc` ownership and live credential hints.

## 2. Repo-aware clean-chroot builds (`scripts/repo-build.sh`)

Implementation status: `scripts/repo-build.sh` now derives local package
dependencies from `makepkg --printsrcinfo`, topologically orders the
requested/full package set, supports `--dry-run`/`--print-plan`, and injects
freshly built or previously verified local archives into each disposable
devtools chroot copy via `extra-x86_64-build -- -I <absolute-package-path> ...`.
Offline pytest coverage is in `tests/unit/test_repo_build.py`; real
`extra-x86_64-build` execution still awaits a host with working sudo/devtools
chroot access.

- [x] In `scripts/repo-build.sh`, build local packages in dependency order:
      derive each package's dependencies from `makepkg --printsrcinfo` (after
      `bash -n`), treat names matching another package under `packages/` as
      local dependencies, topologically sort the requested/full package set,
      and fail clearly on dependency cycles or missing local packages.
      (Covered offline by `tests/unit/test_repo_build.py`.)
- [x] In clean-chroot mode, collect already-built archives for local
      dependencies (from the current run or existing `$REPO_DIR` archives) and
      pass them into the disposable chroot copy via
      `extra-x86_64-build -- -I <absolute-package-path> ...` so `makechrootpkg`
      installs them with `pacman -U` before `makepkg --syncdeps` runs. Do not
      modify the shared devtools chroot root, host `/etc/pacman.conf`, or
      weaken signature settings; keep devtools' local-file signature policy
      unchanged and sign published packages with `LITHOS_GPG_KEY` as before.
      (Argument construction and invocation are verified offline with a fake
      `extra-x86_64-build`; real devtools execution is tracked below.)
- [x] If a requested package's local dependency has not been built and is not
      available as a verified archive in `$REPO_DIR`, fail with an actionable
      message (build the dependency first or run the full package set) instead
      of silently building locally or skipping dependency checks.
- [x] Keep `--local` behavior (`makepkg --nodeps --noconfirm`) unchanged and
      make sure `--clean-chroot` still requires `extra-x86_64-build` and
      cannot fall back to `--local`.
- [x] Confirm the build order works for the existing graph: leaf packages
      (`lithpkg`, `lithos-branding`, `lithos-skel`, `lithos-sddm-theme`,
      `lithos-plymouth-theme`, `lithos-hooks`, `lithos-mirrorlist`,
      `lithos-keyring`) before `lithos-desktop-kde` (which
      depends on `lithos-branding`, `lithos-skel`, `lithos-sddm-theme`, and
      `lithos-plymouth-theme`). (Verified with `scripts/repo-build.sh --dry-run`
      and the synthetic graph tests in `tests/unit/test_repo_build.py`.)
- [ ] Verify on an Arch host with working `sudo`/`extra-x86_64-build`:
      `scripts/repo-build.sh --clean-chroot` builds every package with
      `namcap` passing, and a standalone
      `scripts/repo-build.sh --clean-chroot lithos-desktop-kde` succeeds after
      dependencies exist (or fails with the documented actionable message).
      Record the command output and host/devtools versions in the PR. (Still
      pending: this host does not have working sudo/devtools chroot access.)
- [x] Add offline static/unit coverage for ordering, cycle detection, missing
      local dependency diagnostics, and clean-chroot `-I` argument
      construction (`tests/unit/test_repo_build.py` plus
      `--dry-run`/`--print-plan`).
- [ ] Add a clean-chroot CI job when the runner supports nested devtools
      chroots (Phase 6).

## 3. `[lithos]` ISO wiring and verification

Depends on sections 0–2 and the real keyring/mirror/hosting inputs. The
current `iso/pacman.conf` and live pacman config use only official Arch
repositories; `iso/packages.x86_64.*` install no `[lithos]` packages.

### Wiring

- [ ] Add a `[lithos]` section to `iso/pacman.conf` with
      `SigLevel = Required DatabaseOptional` and real HTTPS server(s).
      Remember `mkarchiso`/`pacstrap` read `iso/pacman.conf` on the **host**
      before the target root exists, so `Include = /etc/pacman.d/lithos-mirrorlist`
      only works there if that file exists on the build host. Use explicit
      HTTPS `Server` lines or a generated build-time config; never commit a
      temporary local path, `file://`, `TrustAll`, or `SigLevel = Never`.
- [ ] Add the same `[lithos]` repository section to the live pacman config
      copied by `customize_airootfs.sh` (once `lithos-mirrorlist` is installed,
      `Include = /etc/pacman.d/lithos-mirrorlist` is available in the target
      root). Keep repository order with `[lithos]` taking precedence over
      official repos if names ever collide.
- [ ] During ISO build, make the Lithos public key trusted for pacman
      signature verification without disabling checks. Note that `mkarchiso`
      calls `pacstrap -G` (it avoids copying the host keyring into the target
      root), while `pacstrap` verifies packages using the build-time pacman
      `GPGDir`; provision a build-only pacman keyring/GPGDir (or the host
      pacman keyring, per local policy) containing the Lithos public key from
      `lithos-keyring`, and verify a build fails when a package or database
      signature is missing or from the wrong key.
- [ ] Add the installed-system packages needed by both ISO variants to
      `iso/packages.x86_64.minimal` and `iso/packages.x86_64` without
      duplicating existing entries: `lithos-keyring`, `lithos-mirrorlist`,
      `lithos-branding`, `lithos-skel`, `lithos-sddm-theme`,
      `lithos-plymouth-theme`, `lithos-desktop-kde`, `lithos-hooks`, and
      `lithpkg` (or an explicit documented subset if a package is pulled by a
      meta-package; `make check` enforces no duplicate package lines).
- [ ] Ensure `lithos-keyring` installs
      `/usr/share/pacman/keyrings/lithos.gpg` and `pacman-init.service`'s
      `pacman-key --init` + `pacman-key --populate` populates both Arch and
      Lithos keys in the live tmpfs keyring. Verify the live keyring contains
      the pinned Lithos fingerprint and `[lithos]` package/database signatures
      verify.
- [ ] Ensure installed systems get `/etc/pacman.conf` with the signed
      `[lithos]` repository and `/etc/pacman.d/lithos-mirrorlist` from the
      package (not a loose live copy); do not ship the tmpfs keyring or live
      keyring mount to installed systems.
- [ ] Complete the canonical-source flip in section 1 in the same change so
      the ISO has no duplicate loose copies of assets owned by `[lithos]`
      packages.
- [ ] Update tests/docs/CI references: `Makefile` checks no longer require
      `iso/airootfs/usr/local/bin/lithpkg`; README/docs/AGENTS no longer say
      "ISO does not consume `[lithos]`"; `docs/ROADMAP.md` and
      `docs/ARCHITECTURE.md` checklists record actual evidence.

### Verification

- [ ] Build a signed staging repo with the real signing workflow, stage flat
      files, and pass `scripts/repo-publish-check.sh` with the pinned
      fingerprint.
- [ ] `scripts/repo-build.sh --clean-chroot` passes for all packages.
- [ ] `make check`, `make test-unit`, `make check-packages`, `shellcheck`,
      `namcap`, and `grub-script-check`/`qmllint` pass.
- [ ] Build both `VARIANT=minimal` and `VARIANT=full` ISOs. Confirm
      `mkarchiso` installs `[lithos]` packages with verified signatures (and
      fails on an unsigned/tampered test repo).
- [ ] Inspect the live root: `pacman -Qo` resolves every Lithos-owned asset
      to a package; `/usr/bin/lithpkg` exists; no duplicate loose
      `/usr/share/lithos/...` overlay copies remain; live-only
      `theme.conf.user`, live sudoers, `pacman-init.service`, and archiso
      mkinitcpio hooks are present only in the live ISO, not in installed
      package payloads.
- [ ] Run QEMU BIOS and UEFI smoke tests (`scripts/qemu-smoke.sh bios` and
      `scripts/qemu-smoke.sh efi`) with serial assertions for successful boot,
      SDDM/Plasma readiness, and no failed units; verify `pacman -Syu` works in
      the live environment with `[lithos]` enabled.
- [ ] Record what was verified and what remains pending (for example real
      hardware/Secure Boot) honestly in the PR and roadmap.
