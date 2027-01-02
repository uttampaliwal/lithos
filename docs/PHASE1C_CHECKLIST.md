# Phase 1C Switchover Checklist

**Status: Signed release refresh and minimal/full ISO QEMU BIOS/UEFI
verification complete (2026-12-29); offline custody, manual visual/hardware
checks, and open follow-ups remain pending.** The canonical-source flip,
live-only `iso/airootfs/` allowlist, active HTTPS `lithos-mirrorlist`,
`[lithos]` build/live pacman wiring, package-list coverage, and disposable
build-only keyring are implemented and statically validated. The signed GitHub
Releases `repo-x86_64` repository now contains 22 assets: the six refreshed
`0.2.0-2` packages (`lithos-mirrorlist`, `lithos-branding`, `lithos-skel`,
`lithos-sddm-theme`, `lithos-plymouth-theme`, `lithos-desktop-kde`), the three
unchanged baseline packages (`lithos-hooks 0.2.0-1`, `lithos-keyring 0.2.0-1`,
`lithpkg 1.0.0-1`), and flat metadata/signatures. Both the minimal and full
serial ISOs built against that signed release passed the 22-check QEMU smoke
test in BIOS and UEFI modes, including no failed systemd units and live
`pacman -Syu` syncing the signed `[lithos]` repository; SDDM screendumps for
both variants confirm the Riven Crest theme and live-login hint. Remaining
Phase 1C evidence includes offline secret-key/revocation custody verification,
a manual full visual pass (GRUB, Plymouth password-dialog hiding, full Plasma
user-session login), real hardware/Secure Boot, standalone clean-chroot and
archive-level `namcap` follow-ups, and the open items recorded below. Do not
check off an item until the listed command or test passes and record the
evidence here or in the PR.

Nothing in Phase 1C may weaken pacman signature verification: remote
repositories must use `SigLevel = Required DatabaseOptional`, live/installed
configs must never contain `TrustAll` or `SigLevel = Never`, and production
private keys must never be committed. Phase 2A installer foundation work
(pure core, selected-username validation/reservation, cleanup/verifier,
wrappers, `users.conf`/`removeuser.conf`, branding/config scaffolding, and
offline tests under `installer/calamares/`) has begun; `iso/airootfs/`,
`iso/pacman.conf`, and the live installer remain unchanged, and the only
`iso/` edit is adding `firewalld` to `iso/packages.x86_64.minimal` (not yet
rebuilt into an ISO). Do not wire Calamares or replace the live ISO installer
until the Phase 1 exit gate and open items close.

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
- [x] Real HTTPS hosting for repository metadata/packages exists and its URL
      shape matches the published files (GitHub Releases flat filenames per
      ADR-0013, or a nested mirror layout). No placeholder URL, HTTP-only
      mirror, or local `file://` path is committed to production config.
      - Evidence (2026-12-29): `uttampaliwal/lithos` is public; tag
        `repo-x86_64` hosts exactly 22 flat assets under
        `https://github.com/uttampaliwal/lithos/releases/download/repo-x86_64`:
        9 package archives + 9 `.sig` files + `lithos.db`/`lithos.files` + their
        2 `.sig` files. It serves the six `0.2.0-2` packages plus the three
        unchanged baseline packages (`lithos-hooks 0.2.0-1`,
        `lithos-keyring 0.2.0-1`, `lithpkg 1.0.0-1`), and the obsolete
        `0.2.0-1` archives/signatures for the six updated packages were removed.
        Remote metadata matches the preflight-validated staged bytes, gpg
        signatures verify against pinned master fingerprint
        `A47983A166F45DCE40B4F1023275A3B627D50F47`, and `lithos.db` advertises
        all nine expected entries. Anonymous GET of `.../repo-x86_64/lithos.db`
        returns HTTP 200 and the flat URL shape matches `lithos-mirrorlist` and
        the explicit build-time server in `iso/pacman.conf`.
- [x] `packages/lithos-mirrorlist/lithos-mirrorlist` contains real active
      HTTPS `Server` lines for the hosting layout, remains in `backup=()`,
      and rebuilds cleanly.
      - Evidence (2026-12-28): `0.2.0-2` ships active
        `Server = https://github.com/uttampaliwal/lithos/releases/download/repo-x86_64`,
        remains in `backup=()`, `sha256sums` is
        `911d27e7b109dafd8f4cd5633ce28684fc236284a597b5498fc7a4a9e3fa1312`,
        `.SRCINFO` is updated, and `scripts/package-smoke.sh` built
        `lithos-mirrorlist-0.2.0-2` locally. The maintainer clean-chroot rebuild
        was signed and published to `repo-x86_64` on 2026-12-29; the obsolete
        `lithos-mirrorlist-0.2.0-1` archive/signature was removed.
- [x] A full signed build passes `scripts/repo-build.sh --clean-chroot` and
      `scripts/repo-publish-check.sh --repo-dir <flat-staging> --gpg-key
      <fingerprint>` using a staging directory of real regular files (`cp -L`).
      The staging directory has no symlinks, no raw `lithos.db.tar.*` /
      `lithos.files.tar.*` duplicates, no orphaned/missing signatures, and no
      asset `>= 2 GiB`.
      - Evidence (2026-12-28 baseline, 2026-12-29 refresh): the maintainer
        completed an authoritative signed clean-chroot build of all nine
        baseline packages, then rebuilt/signed the six updated `0.2.0-2`
        packages while retaining the three unchanged baseline archives and
        regenerating `lithos.db`/`lithos.files` with all nine entries.
        `build/publish/` was staged with `cp -L` as 22 flat regular files (9
        archives, 9 `.sig`, `lithos.db`/`lithos.files` + 2 `.sig`; no symlinks
        or raw `.tar.*` duplicates), and `scripts/repo-publish-check.sh --repo-dir
        build/publish --gpg-key A47983A166F45DCE40B4F1023275A3B627D50F47` passed
        with pinned master fingerprint `A47983A166F45DCE40B4F1023275A3B627D50F47`
        (`11 assets and 11 signatures validated`, with bidirectional DB/archive
        consistency). The validated assets were uploaded in safe order and the
        obsolete `0.2.0-1` assets deleted; see section 3 verification.
        `scripts/package-smoke.sh` and CI also cover the `--local` build,
        throwaway-key signing (temporary `GNUPGHOME`, discarded), `cp -L` flat
        staging, and pinned preflight for the current tree.
- [x] The real signing subkey is available only to the signing workflow; build
      and verification environments need only the public key.
      - Evidence (2026-12-28): the local/default GNUPGHOME has no private
        Lithos keys; `scripts/prepare-build-keyring.sh` populates a disposable
        keyring from the Arch public keyring and public
        `packages/lithos-keyring/lithos.gpg` only (generating only an ephemeral
        local pacman master key inside the temporary keyring), and
        `scripts/build-iso.sh` removes it on exit. Positive `pacman --config ...
        -Sy` probe against `repo-x86_64` passed with
        `SigLevel = Required DatabaseOptional` and the pinned public key;
        negative probes rejected an unsigned package (`failed retrieving
        ...pkg.tar.zst.sig`) and a package signed by a wrong key (`required key
        missing from keyring`). `scripts/package-smoke.sh` uses a throwaway GPG
        key inside a temporary `GNUPGHOME` and deletes it on exit.

## 1. Canonical-source flip (`iso/airootfs/` becomes live-only)

Goal: installed-system assets have one canonical copy under `packages/` (or
shared non-live templates under `configs/`), and the ISO gets them by
installing `[lithos]` packages instead of overlaying duplicate files.

### Inventory and ownership

- [x] Run and classify the current duplicates:

  ```bash
  find packages -type l -printf '%p -> %l\n' | sort
  find iso/airootfs/usr/share -type f -o -type l | sort
  find iso/airootfs -mindepth 1 \( -type f -o -type l \) -printf '%p\n' | sort
  ```

  - Evidence (2026-12-28): `find packages -type l` returns only
    `packages/lithpkg/lithpkg.py -> ../../tools/lithpkg/lithpkg.py`;
    `find iso/airootfs` returns exactly the 13 live-only files listed below.
- [x] Move the canonical installed-system files with `git mv` into their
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
  - Evidence (2026-12-28): all five shared trees were flipped with `git mv`;
    `PKGBUILD` `source=()` names and `sha256sums=()` values remain unchanged
    and `scripts/package-smoke.sh` verified the hashes by building every
    package from the moved files. No shared non-live templates currently
    require `configs/`. The only live-only SDDM asset left in `iso/airootfs/`
    is `theme.conf.user`.
- [x] Remove package-local symlinks that point back into `iso/airootfs/`; keep
      only intentional symlinks to canonical `tools/`/`configs/` files (for
      example `packages/lithpkg/lithpkg.py -> ../../tools/lithpkg/lithpkg.py`)
      and make sure `scripts/repo-build.sh` still dereferences them in staging.
      - Evidence (2026-12-28): only the intentional `lithpkg` symlink remains;
        `scripts/repo-build.sh` stages package sources through its dereferencing
        copy path and `scripts/package-smoke.sh` built all packages including
        `lithpkg` successfully. `make check` enforces the single allowed package
        symlink and rejects package source symlinks into `iso/airootfs/`.
- [x] Delete the now-package-owned shared files from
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
  - Evidence (2026-12-28): final live-only allowlist is exactly 13 files:
    `etc/mkinitcpio.conf.d/archiso.conf`,
    `etc/pacman.d/hooks/uncomment-mirrors.hook`,
    `etc/pacman.d/mirrorlist`, `etc/plymouth/plymouthd.conf`,
    `etc/resolv.conf`, `etc/sddm.conf`, `etc/sudoers.d/lithos`,
    `etc/systemd/system/etc-pacman.d-gnupg.mount`,
    `etc/systemd/system/pacman-init.service`,
    `root/customize_airootfs.sh`, `usr/local/bin/lithos-install`,
    `usr/share/lithos/config/pacman.conf`, and
    `usr/share/sddm/themes/lithos/theme.conf.user`.
- [x] Delete `iso/airootfs/usr/local/bin/lithpkg`; keep
      `tools/lithpkg/lithpkg.py` as the single canonical implementation and let
      the `lithpkg` package install `/usr/bin/lithpkg`.
      - Evidence (2026-12-28): staged deletion of
        `iso/airootfs/usr/local/bin/lithpkg`; `iso/profiledef.sh` no longer
        lists it; both package lists install `lithpkg` from `[lithos]`;
        `scripts/qemu-smoke.sh` asserts `/usr/bin/lithpkg` exists and
        `/usr/local/bin/lithpkg` is absent.
- [x] Update `Makefile` static checks: remove the live `lithpkg` byte-identical
      `cmp` check, the `iso/airootfs/usr/local/bin/lithpkg` Python AST check,
      and any `iso` path assumptions; keep version-sync checks working with
      whatever live-only `theme.conf.user` path remains.
      - Evidence (2026-12-28): `make check` now checks shell syntax/Python,
        package symlink isolation, package-list coverage of all nine local
        packages, `[lithos]` wiring and signature policy, QML/GRUB, version sync
        (using live-only `theme.conf.user` for the live SDDM subtitle), and
        `.SRCINFO` freshness; `make check` passes on the host (optional
        `ruff`/`namcap`/`shellcheck`/`pytest` unavailable warnings only).
- [x] Update `iso/profiledef.sh` `file_permissions` (remove
      `/usr/local/bin/lithpkg`; keep live-only sensitive entries) and
      `customize_airootfs.sh` so it no longer copies removed loose trees
      except through installed package paths such as
      `/usr/share/lithos/skel/`.
      - Evidence (2026-12-28): removed live `lithpkg` permission entry;
        `customize_airootfs.sh` installs live pacman config from
        `/usr/share/lithos/config/pacman.conf`, seeds `/usr/lib/os-release`
        from package `/usr/share/lithos/os-release` while preserving
        mkarchiso's appended `IMAGE_ID`/`IMAGE_VERSION` lines, restores live
        Plymouth configuration, and copies `/usr/share/lithos/skel/.` from the
        `lithos-skel` package; `/etc/sddm.conf` and `theme.conf.user` remain
        live-only overlays.
- [x] Update `packages/README.md`, `README.md`, `AGENTS.md`,
      `docs/ARCHITECTURE.md`, `docs/building.md`, and
      `docs/live-environment.md` to describe the new canonical layout and
      remove stale "package-local symlinks to `iso/airootfs/`" statements.
      - Evidence (2026-12-28): all listed docs plus per-package READMEs,
        `SECURITY.md`, `docs/DECISIONS.md`, `docs/ROADMAP.md`, and
        `docs/testing.md` were updated for the canonical layout, active
        mirrorlist, `[lithos]` wiring, build-only keyring, and pending
        maintainer verification. `packages/lithos-keyring/README.md` and
        `packages/lithos-mirrorlist/README.md` also document the active setup.

### Verification

- [x] `find packages -type l` shows only intentional links to `tools/` or
      `configs/`; no package source points into `iso/airootfs/`.
      - Evidence (2026-12-28): only
        `packages/lithpkg/lithpkg.py -> ../../tools/lithpkg/lithpkg.py`;
        `make check` passes its symlink-isolation validation.
- [x] Package archives contain the expected installed paths and **never**
      contain live-only artifacts. Extract/list archives with `bsdtar -tf`
      and confirm no `sudoers.d/lithos`, `theme.conf.user`, live user/password,
      `pacman-init.service`, or `etc-pacman.d-gnupg.mount`.
      - Evidence (2026-12-28): `bsdtar -tf` on the nine baseline archives in
        `build/publish/` confirmed expected paths only: branding (`os-release`,
        `branding.json`, wallpaper, hook/script), desktop Look-and-Feel,
        hooks, keyring (`lithos.gpg`, `lithos-trusted`, `lithos-revoked`,
        `.INSTALL`), mirrorlist (`etc/pacman.d/lithos-mirrorlist`), Plymouth
        theme + trigger-only initcpio file, SDDM theme without
        `theme.conf.user`, skel files, and `/usr/bin/lithpkg`. None contain
        `sudoers.d/lithos`, `theme.conf.user`, live user/password,
        `pacman-init.service`, or `etc-pacman.d-gnupg.mount`.
        `scripts/package-smoke.sh` also built the current tree including
        `lithos-mirrorlist-0.2.0-2`, and the maintainer's 2026-12-29 clean-chroot
        rebuild replaced the six `0.2.0-2` archives published to `repo-x86_64`
        (archive payloads were not re-listed after the refresh; QEMU live-root
        ownership checks above cover the published set).
- [x] `find iso/airootfs` matches the documented live-only allowlist; every
      shared branding/theme/skel/tool asset is absent from `iso/airootfs/`.
      - Evidence (2026-12-28): 13 files listed above; no shared theme, skel,
        wallpaper, or `lithpkg` assets remain in `iso/airootfs/`.
- [ ] `make check`, `make test-unit`, `scripts/repo-build.sh --local`, and
      `namcap` on every built archive pass.
      - Progress (2026-12-29): `make check` passed (including `ruff check`,
        `ruff format --check`, `shellcheck`, `namcap PKGBUILD`,
        `grub-script-check`, `qmllint`, and 97 unit tests), `make test-unit`
        passed (97 tests), and `make check-packages` passed. CI runs
        `scripts/package-smoke.sh` (all nine `--local` package builds,
        ephemeral signing, `cp -L` staging, pinned publish preflight). Ad-hoc
        `namcap` over the nine published archives exits 0 but reports
        pre-existing warnings and one error (`lithos-branding`: missing
        `hicolor-icon-theme` dependency) for a follow-up package release, so
        this item remains open.
      - Progress (2026-12-29, Phase 2A): added `hicolor-icon-theme` to
        `depends` and bumped `packages/lithos-branding` to `pkgrel=3` with
        regenerated `.SRCINFO`; not yet rebuilt in a clean chroot, signed, or
        republished to `repo-x86_64`, and archive-level `namcap` must be re-run
        on the rebuilt archive before this item can close.
- [x] `packages/lithos-plymouth-theme` and `lithos-sddm-theme` package builds
      still exclude `/etc` ownership and live credential hints.
      - Evidence (2026-12-28): archive listings show only `usr/...` paths for
        both; `lithos-sddm-theme` contains no `theme.conf.user` and
        `lithos-plymouth-theme` contains no `/etc` ownership. Their PKGBUILDs
        own only `/usr/share/sddm/themes/lithos/*` and
        `/usr/share/plymouth/themes/lithos/*` plus the trigger-only initcpio
        install file; `packages/lithos-sddm-theme/theme.conf` sets
        `showLiveHint=false` and QML defaults it to false.

## 2. Repo-aware clean-chroot builds (`scripts/repo-build.sh`)

Implementation status: `scripts/repo-build.sh` derives local package
dependencies from `makepkg --printsrcinfo`, topologically orders the
requested/full package set, supports `--dry-run`/`--print-plan`, and injects
freshly built or previously verified local archives into each disposable
devtools chroot copy via `extra-x86_64-build -- -I <absolute-package-path> ...`.
Offline pytest coverage is in `tests/unit/test_repo_build.py`. A baseline
signed clean-chroot build of all nine packages was completed by the maintainer,
and the six updated `0.2.0-2` packages were rebuilt/signed in a clean chroot on
2026-12-29; a standalone single-package invocation for `lithos-desktop-kde` has
not been separately recorded.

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
      Record the command output and host/devtools versions in the PR.
      - Progress (2026-12-29): maintainer completed signed clean-chroot builds
        of all nine baseline packages and the refreshed six-package combined
        Phase 1C + Riven Crest `0.2.0-2` set, published to `repo-x86_64`; this
        host does not have working sudo/devtools chroot access, and a standalone
        single-package `lithos-desktop-kde` check is not separately recorded.
- [x] Add offline static/unit coverage for ordering, cycle detection, missing
      local dependency diagnostics, and clean-chroot `-I` argument
      construction (`tests/unit/test_repo_build.py` plus
      `--dry-run`/`--print-plan`).
- [ ] Add a clean-chroot CI job when the runner supports nested devtools
      chroots (Phase 6).

## 3. `[lithos]` ISO wiring and verification

Depends on sections 0–2 and the real keyring/mirror/hosting inputs. The wiring
is implemented in-tree: `iso/pacman.conf` and the live
`/usr/share/lithos/config/pacman.conf` enable `[lithos]`, both package lists
install all nine Lithos packages, and `scripts/build-iso.sh` +
`scripts/prepare-build-keyring.sh` supply a disposable public-only build
keyring. Both the minimal and full serial ISOs built against the refreshed
signed repository and passed the 22-check QEMU BIOS/UEFI smoke tests on
2026-12-29; remaining follow-ups are tracked below.

### Wiring

- [x] Add a `[lithos]` section to `iso/pacman.conf` with
      `SigLevel = Required DatabaseOptional` and real HTTPS server(s).
      Remember `mkarchiso`/`pacstrap` read `iso/pacman.conf` on the **host**
      before the target root exists, so `Include = /etc/pacman.d/lithos-mirrorlist`
      only works there if that file exists on the build host. Use explicit
      HTTPS `Server` lines or a generated build-time config; never commit a
      temporary local path, `file://`, `TrustAll`, or `SigLevel = Never`.
      - Evidence (2026-12-28): `iso/pacman.conf` adds `[lithos]` with
        `SigLevel = Required DatabaseOptional` and explicit
        `Server = https://github.com/uttampaliwal/lithos/releases/download/repo-x86_64`;
        `make check` validates the policy.
- [x] Add the same `[lithos]` repository section to the live pacman config
      copied by `customize_airootfs.sh` (once `lithos-mirrorlist` is installed,
      `Include = /etc/pacman.d/lithos-mirrorlist` is available in the target
      root). Keep repository order with `[lithos]` taking precedence over
      official repos if names ever collide.
      - Evidence (2026-12-28):
        `iso/airootfs/usr/share/lithos/config/pacman.conf` adds `[lithos]` with
        `SigLevel = Required DatabaseOptional` and
        `Include = /etc/pacman.d/lithos-mirrorlist`; `customize_airootfs.sh`
        installs it to `/etc/pacman.conf`.
- [x] During ISO build, make the Lithos public key trusted for pacman
      signature verification without disabling checks. Note that `mkarchiso`
      calls `pacstrap -G` (it avoids copying the host keyring into the target
      root), while `pacstrap` verifies packages using the build-time pacman
      `GPGDir`; provision a build-only pacman keyring/GPGDir (or the host
      pacman keyring, per local policy) containing the Lithos public key from
      `lithos-keyring`, and verify a build fails when a package or database
      signature is missing or from the wrong key.
      - Evidence (2026-12-28): `scripts/prepare-build-keyring.sh` creates a
        disposable build-only keyring with Arch + public Lithos keys (plus an
        ephemeral local pacman master key) and writes a temporary
        `pacman.conf` with a build-only `GPGDir`; `scripts/build-iso.sh` passes
        it to `mkarchiso -C` and cleans up. Positive `-Sy` probe against
        `repo-x86_64` passed; negative probes rejected an unsigned package and
        a wrong-key-signed package; helper `--help` and syntax checks pass.
- [x] Add the installed-system packages needed by both ISO variants to
      `iso/packages.x86_64.minimal` and `iso/packages.x86_64` without
      duplicating existing entries: `lithos-keyring`, `lithos-mirrorlist`,
      `lithos-branding`, `lithos-skel`, `lithos-sddm-theme`,
      `lithos-plymouth-theme`, `lithos-desktop-kde`, `lithos-hooks`, and
      `lithpkg` (or an explicit documented subset if a package is pulled by a
      meta-package; `make check` enforces no duplicate package lines).
      - Evidence (2026-12-28): both lists include all nine packages
        (`minimal` 87 direct packages, `full` 195 direct packages); `make
        check` enforces no duplicates and coverage of every local PKGBUILD.
        (`minimal` is now 88 direct packages after adding `firewalld` for the
        Phase 2A Offline payload gate; no ISO has been rebuilt since that list
        edit.)
- [x] Ensure `lithos-keyring` installs
      `/usr/share/pacman/keyrings/lithos.gpg` and `pacman-init.service`'s
      `pacman-key --init` + `pacman-key --populate` populates both Arch and
      Lithos keys in the live tmpfs keyring. Verify the live keyring contains
      the pinned Lithos fingerprint and `[lithos]` package/database signatures
      verify.
      - Evidence (2026-12-28): `pacman-init.service` runs `pacman-key --init`
        then `pacman-key --populate archlinux lithos`; keyring archive payload
        includes all three keyring files; `scripts/qemu-smoke.sh` now asserts
        `pacman-init.service` is active and the pinned master fingerprint
        `A47983A166F45DCE40B4F1023275A3B627D50F47` is listed. Runtime live
        verification is tracked under Verification.
- [ ] Ensure installed systems get `/etc/pacman.conf` with the signed
      `[lithos]` repository and `/etc/pacman.d/lithos-mirrorlist` from the
      package (not a loose live copy); do not ship the tmpfs keyring or live
      keyring mount to installed systems.
      - Progress (2026-12-28): `lithos-mirrorlist` is a package-owned regular
        file and the live tmpfs keyring units exist only in `iso/airootfs/`;
        neither keyring unit nor live user/sudoers is in any package archive.
        Stock `archinstall` does not yet configure a target `/etc/pacman.conf`
        with `[lithos]`; enabling `[lithos]` on installed systems remains
        Phase 2 installer work. Phase 2A adds standalone/Calamares target
        cleanup and verifier logic (`installer/calamares/`) that enforces
        `SigLevel = Required DatabaseOptional`, rejects `TrustAll`, and cleans
        live keyring artifacts on a mounted target tree (offline unit-tested;
        Phase 2B-1 package sources now exist, but publication, ISO wiring, and
        QEMU install testing remain pending).
- [x] Complete the canonical-source flip in section 1 in the same change so
      the ISO has no duplicate loose copies of assets owned by `[lithos]`
      packages. (Evidence in section 1: 13-file live-only allowlist, single
      intentional package symlink.)
- [x] Update tests/docs/CI references: `Makefile` checks no longer require
      `iso/airootfs/usr/local/bin/lithpkg`; README/docs/AGENTS no longer say
      "ISO does not consume `[lithos]`"; `docs/ROADMAP.md` and
      `docs/ARCHITECTURE.md` checklists record actual evidence.
      - Evidence (2026-12-28): `Makefile`, CI shellcheck list, `qemu-smoke.sh`,
        `packages/README.md`, package READMEs, `README.md`, `AGENTS.md`,
        `SECURITY.md`, `docs/{ARCHITECTURE,ROADMAP,building,live-environment,DECISIONS,testing,README,PHASE1C_CHECKLIST}.md`
        updated with current-state notes and exact pending maintainer steps.

### Verification

- [x] Build a signed staging repo with the real signing workflow, stage flat
      files, and pass `scripts/repo-publish-check.sh` with the pinned
      fingerprint.
      - Evidence (2026-12-29): baseline signed clean-chroot repo passed
        (`11 assets and 11 signatures validated`; pinned master fingerprint
        `A47983A166F45DCE40B4F1023275A3B627D50F47`) and was uploaded to
        `repo-x86_64`. The combined Phase 1C + Riven Crest staging passed the
        same preflight with 22 flat regular files (9 archives, 9 `.sig`, 4
        metadata/sig), pinned master fingerprint
        `A47983A166F45DCE40B4F1023275A3B627D50F47`, signing subkey
        `B844C3EE96D7A210443B48417F863EF91417BE21`, and bidirectional DB/archive
        consistency. New package assets were uploaded first; `lithos.db`/
        `lithos.files` and signatures were clobber-uploaded next, downloaded
        and byte-compared against `build/publish/`, signature-verified, and
        checked for all nine expected DB entries; only then were the 12
        obsolete `0.2.0-1` assets deleted. Final `gh release view` showed exactly
        22 expected assets.
- [x] `scripts/repo-build.sh --clean-chroot` passes for all packages.
      - Evidence (2026-12-28 baseline, 2026-12-29 refresh): maintainer
        completed signed clean-chroot baseline builds for all nine packages and
        clean-chroot refresh builds for the six updated `0.2.0-2` packages; the
        combined nine-entry `lithos.db` was published and verified. (A
        standalone single-package invocation remains recorded as not separately
        verified in section 2.)
- [x] `make check`, `make test-unit`, `make check-packages`, `shellcheck`,
      `namcap`, and `grub-script-check`/`qmllint` pass.
      - Evidence (2026-12-29): on this host with the temporary QA toolchain,
        `make check` passed (`ruff check`, `ruff format --check`, `shellcheck`,
        `namcap PKGBUILD`, `grub-script-check`, `qmllint`, 97 unit tests),
        `make test-unit` passed (97 tests), and `make check-packages` passed.
        Ad-hoc archive-level `namcap` warnings are recorded in section 1.
- [x] Build both `VARIANT=minimal` and `VARIANT=full` ISOs. Confirm
      `mkarchiso` installs `[lithos]` packages with verified signatures (and
      fails on an unsigned/tampered test repo).
      - Evidence (2026-12-29): minimal serial ISO built against the refreshed
        signed repository with
        `make build VARIANT=minimal KERNEL_PARAMS="quiet splash cow_spacesize=50% console=ttyS0"`
        -> `out/lithos-0.2.0-x86_64.iso` (2.1 GiB, SHA-256
        `8649378513ec825e8d7e0118d52dd0311b4cccaf169158732a0865da7bbaaa7a`);
        full serial ISO built with `make build VARIANT=full OUT_DIR=out/full
        KERNEL_PARAMS="quiet splash cow_spacesize=50% console=ttyS0"` ->
        `out/full/lithos-0.2.0-x86_64.iso` (3.6 GiB, SHA-256
        `7d0830a8a325cddec42c8c1cdb304c23504f76e70b9e4f286392af9924578b48`).
        `mkarchiso` installed all nine `[lithos]` packages (six at `0.2.0-2`)
        into both images with signature checking enabled (verified in-QEMU by
        `pacman -Q`/`-Qo` checks); direct pacman signature probes in section 0
        rejected unsigned and wrong-key packages. A negative `mkarchiso`
        invocation against a local `file://` copy of the unsigned staged
        packages (`repo-add` without `.sig` files, `packages.x86_64.minimal`)
        failed with rc=1: pacman refused the transaction with `failed
        retrieving file 'lithos-branding-0.2.0-2-any.pkg.tar.zst.sig'` and
        `Failed to install packages to new root`, confirming `SigLevel =
        Required DatabaseOptional` blocks unsigned packages during ISO build
        (live database sync is also covered by QEMU `pacman -Syu` below).
- [x] Inspect the live root: `pacman -Qo` resolves every Lithos-owned asset
      to a package; `/usr/bin/lithpkg` exists; no duplicate loose
      `/usr/share/lithos/...` overlay copies remain; live-only
      `theme.conf.user`, live sudoers, `pacman-init.service`, and archiso
      mkinitcpio hooks are present only in the live ISO, not in installed
      package payloads.
      - Evidence (2026-12-29): both QEMU smoke runs passed live `pacman -Qo`
        assertions for `/usr/bin/lithpkg`, SDDM `Main.qml`, Plymouth theme
        files, Plasma Look-and-Feel metadata, `lithos` wallpaper, skel `.bashrc`,
        `os-release`, `lithos.gpg`, and `/etc/pacman.d/lithos-mirrorlist`; all
        nine packages and the six `0.2.0-2` versions were reported by `pacman
        -Q`; `/usr/local/bin/lithpkg` is absent; live-only
        `sudoers.d/lithos`, `theme.conf.user`, `pacman-init.service`, and
        archiso mkinitcpio hook are not owned by `[lithos]` packages; live
        `theme.conf.user` contains `showLiveHint=true`. Package archive
        listings and static checks confirm no installed-package payload leaks.
- [x] Run QEMU BIOS and UEFI smoke tests (`scripts/qemu-smoke.sh bios` and
      `scripts/qemu-smoke.sh efi`) with serial assertions for successful boot,
      SDDM/Plasma readiness, and no failed units; verify `pacman -Syu` works in
      the live environment with `[lithos]` enabled.
      - Evidence (2026-12-29): both minimal and full ISOs passed all 22 checks
        in both BIOS and UEFI modes (`scripts/qemu-smoke.sh {bios,efi} <ISO>`).
        The smoke script now asserts `systemctl --failed --no-legend --plain`
        is empty and runs `sudo -n pacman -Syu --noconfirm`: in the full ISO
        run it synchronized `[lithos]`/official databases and reported `there
        is nothing to do`; in the minimal ISO run it additionally upgraded
        `fontconfig` from the official repositories with keyring/integrity
        checks. A Lithos package upgrade itself was not exercised because all
        published versions were already current. The keyring check waits for
        `pacman-init.service` to reach `active (exited)` before asserting the
        pinned Lithos key, eliminating a boot-time race. SDDM screendumps for
        both variants and modes were visually inspected: they show the Riven
        Crest SDDM theme, Lithos live environment branding, and the
        `LIVE LOGIN // username: lithos  password: lithos` hint. Still not
        covered here: a full Plasma user-session login, manual GRUB/Plymouth
        visual checks, physical hardware, and Secure Boot (tracked below).
- [x] Record what was verified and what remains pending (for example real
      hardware/Secure Boot) honestly in the PR and roadmap. (This checklist and
      the current docs record exact evidence and pending items.)

## Maintainer steps used to finish Phase 1C verification (completed 2026-12-29)

Steps 1–4 below were completed on 2026-12-29; the section is retained as the
auditable runbook for future package refreshes.

The combined Phase 1C + Riven Crest release train updates six packages to
`0.2.0-2`: `lithos-mirrorlist`, `lithos-branding`, `lithos-skel`,
`lithos-sddm-theme`, `lithos-plymouth-theme`, and `lithos-desktop-kde`. The
three unchanged packages remain at `lithos-hooks 0.2.0-1`,
`lithos-keyring 0.2.0-1`, and `lithpkg 1.0.0-1`. One signed rebuild/republish
and ISO/QEMU pass verifies both changes.

Run the following from the repository root on the signed clean-chroot host,
with the offline signing keyring available and `LITHOS_GPG_KEY` exported. The
primary sequence rebuilds only the six updated packages while retaining the
three untouched packages in the same `lithos.db`/`lithos.files`. If the local
baseline repository directory is missing, restore all nine signed baseline
packages plus `lithos.db`/`lithos.files` into `build/repo/x86_64/`, or rebuild
all nine from scratch with `scripts/repo-build.sh --clean-chroot` after wiping
`build/repo/x86_64/`.

### 1. Clean-chroot rebuild and sign the six updated packages

Start from the existing signed baseline repository in `build/repo/x86_64/`
(all nine packages at `0.2.0-1`/`1.0.0-1` plus signed metadata). Back it up
before deleting anything so an interrupted clean-chroot build can be rolled
back (`rm -rf build/repo/x86_64 && cp -a build/repo/x86_64.bak build/repo/x86_64`).
Remove only the six obsolete `0.2.0-1` archive/signature pairs before
rebuilding so stale files cannot be staged later; `repo-add` replaces their
database entries with the new `0.2.0-2` archives while retaining the other
three package entries.

```bash
export LITHOS_GPG_KEY=A47983A166F45DCE40B4F1023275A3B627D50F47

# Preserve the working signed baseline before removing/rebuilding anything.
if [[ ! -e build/repo/x86_64.bak ]]; then
  cp -a build/repo/x86_64 build/repo/x86_64.bak
fi

for f in \
  lithos-branding-0.2.0-1-any.pkg.tar.zst \
  lithos-sddm-theme-0.2.0-1-any.pkg.tar.zst \
  lithos-plymouth-theme-0.2.0-1-any.pkg.tar.zst \
  lithos-skel-0.2.0-1-any.pkg.tar.zst \
  lithos-desktop-kde-0.2.0-1-any.pkg.tar.zst \
  lithos-mirrorlist-0.2.0-1-any.pkg.tar.zst; do
  rm -f "build/repo/x86_64/$f" "build/repo/x86_64/$f.sig"
done

scripts/repo-build.sh --clean-chroot \
  lithos-branding lithos-skel lithos-sddm-theme \
  lithos-plymouth-theme lithos-desktop-kde lithos-mirrorlist
```

Confirm the refreshed database still contains all nine packages, with the six
updated packages at `0.2.0-2` and the three untouched packages unchanged:

```bash
test "$(bsdtar -tf build/repo/x86_64/lithos.db.tar.gz | grep -c '/desc$')" -eq 9
bsdtar -tf build/repo/x86_64/lithos.db.tar.gz | grep '/desc$' | sort
```

Expected entries:

```text
lithos-branding-0.2.0-2/desc
lithos-desktop-kde-0.2.0-2/desc
lithos-hooks-0.2.0-1/desc
lithos-keyring-0.2.0-1/desc
lithos-mirrorlist-0.2.0-2/desc
lithos-plymouth-theme-0.2.0-2/desc
lithos-sddm-theme-0.2.0-2/desc
lithos-skel-0.2.0-2/desc
lithpkg-1.0.0-1/desc
```

### 2. Stage dereferenced regular files and run the publication preflight

Stage only the nine current archives, their signatures, and the four flat
metadata files. `repo-publish-check.sh` rejects symlinks, missing/orphaned
signatures, stale package archives absent from `lithos.db`, and database
entries missing from the staging directory.

```bash
rm -rf build/publish
mkdir -p build/publish
cp -L build/repo/x86_64/lithos.db build/repo/x86_64/lithos.db.sig \
      build/repo/x86_64/lithos.files build/repo/x86_64/lithos.files.sig \
      build/repo/x86_64/*.pkg.tar.zst build/repo/x86_64/*.pkg.tar.zst.sig \
      build/publish/

# Ensure the active GPG keyring contains the public release key
# (prefix with GNUPGHOME=/path/to/verification-keyring if using a separate one).
scripts/repo-publish-check.sh --repo-dir build/publish \
  --gpg-key "$LITHOS_GPG_KEY"
```

### 3. Upload in safe order, verify remote metadata, then prune old assets

Before uploading anything in this step, confirm the offline backup of the
release secret key and revocation certificate is stored safely off-repo.
(Completed for the 2026-12-29 refresh; offline secret-key/revocation custody
verification itself remains a pending maintainer check.)

Upload the six new package archives and their 12 signatures first, verify they
are downloadable, then replace `lithos.db`/`lithos.files` and their signatures,
verify the remote database contents, and only then delete the obsolete
`0.2.0-1` assets.

```bash
export REPO=uttampaliwal/lithos
export TAG=repo-x86_64
export BASE="https://github.com/$REPO/releases/download/$TAG"

# 3a. Upload new 0.2.0-2 package archives and signatures first.
gh release upload "$TAG" --repo "$REPO" \
  build/publish/lithos-branding-0.2.0-2-any.pkg.tar.zst \
  build/publish/lithos-branding-0.2.0-2-any.pkg.tar.zst.sig \
  build/publish/lithos-skel-0.2.0-2-any.pkg.tar.zst \
  build/publish/lithos-skel-0.2.0-2-any.pkg.tar.zst.sig \
  build/publish/lithos-sddm-theme-0.2.0-2-any.pkg.tar.zst \
  build/publish/lithos-sddm-theme-0.2.0-2-any.pkg.tar.zst.sig \
  build/publish/lithos-plymouth-theme-0.2.0-2-any.pkg.tar.zst \
  build/publish/lithos-plymouth-theme-0.2.0-2-any.pkg.tar.zst.sig \
  build/publish/lithos-desktop-kde-0.2.0-2-any.pkg.tar.zst \
  build/publish/lithos-desktop-kde-0.2.0-2-any.pkg.tar.zst.sig \
  build/publish/lithos-mirrorlist-0.2.0-2-any.pkg.tar.zst \
  build/publish/lithos-mirrorlist-0.2.0-2-any.pkg.tar.zst.sig

for f in \
  lithos-branding-0.2.0-2-any.pkg.tar.zst \
  lithos-branding-0.2.0-2-any.pkg.tar.zst.sig \
  lithos-skel-0.2.0-2-any.pkg.tar.zst \
  lithos-skel-0.2.0-2-any.pkg.tar.zst.sig \
  lithos-sddm-theme-0.2.0-2-any.pkg.tar.zst \
  lithos-sddm-theme-0.2.0-2-any.pkg.tar.zst.sig \
  lithos-plymouth-theme-0.2.0-2-any.pkg.tar.zst \
  lithos-plymouth-theme-0.2.0-2-any.pkg.tar.zst.sig \
  lithos-desktop-kde-0.2.0-2-any.pkg.tar.zst \
  lithos-desktop-kde-0.2.0-2-any.pkg.tar.zst.sig \
  lithos-mirrorlist-0.2.0-2-any.pkg.tar.zst \
  lithos-mirrorlist-0.2.0-2-any.pkg.tar.zst.sig; do
  curl -fsSIL "$BASE/$f" >/dev/null || { echo "missing upload: $f" >&2; exit 1; }
done

# 3b. Replace flat metadata and signatures.
gh release upload "$TAG" --repo "$REPO" --clobber \
  build/publish/lithos.db build/publish/lithos.db.sig \
  build/publish/lithos.files build/publish/lithos.files.sig

# Verify remote metadata matches the preflight-validated staged files and
# still advertises all nine packages with the expected versions.
# If GitHub's CDN briefly serves the pre-clobber metadata for ~10-30 seconds,
# wait ~15 seconds and rerun this loop (or append "?t=$(date +%s)" to "$BASE/$f"
# to bypass a cached response).
for f in lithos.db lithos.db.sig lithos.files lithos.files.sig; do
  curl -fsSL "$BASE/$f" -o "/tmp/$f.remote"
  cmp "build/publish/$f" "/tmp/$f.remote"
done
gpg --verify /tmp/lithos.db.sig.remote /tmp/lithos.db.remote
gpg --verify /tmp/lithos.files.sig.remote /tmp/lithos.files.remote

remote_desc=$(bsdtar -tf /tmp/lithos.db.remote | grep '/desc$' | sort)
printf '%s\n' "$remote_desc"
for p in \
  lithos-branding-0.2.0-2 \
  lithos-skel-0.2.0-2 \
  lithos-sddm-theme-0.2.0-2 \
  lithos-plymouth-theme-0.2.0-2 \
  lithos-desktop-kde-0.2.0-2 \
  lithos-mirrorlist-0.2.0-2 \
  lithos-hooks-0.2.0-1 \
  lithos-keyring-0.2.0-1 \
  lithpkg-1.0.0-1; do
  printf '%s\n' "$remote_desc" | grep -qx "$p/desc" ||
    { echo "unexpected remote DB: missing $p" >&2; exit 1; }
done

# 3c. Delete obsolete 0.2.0-1 assets ONLY after 3a/3b verification passed.
# Keep lithos-hooks-0.2.0-1, lithos-keyring-0.2.0-1, and lithpkg-1.0.0-1.
for f in \
  lithos-branding-0.2.0-1-any.pkg.tar.zst \
  lithos-branding-0.2.0-1-any.pkg.tar.zst.sig \
  lithos-skel-0.2.0-1-any.pkg.tar.zst \
  lithos-skel-0.2.0-1-any.pkg.tar.zst.sig \
  lithos-sddm-theme-0.2.0-1-any.pkg.tar.zst \
  lithos-sddm-theme-0.2.0-1-any.pkg.tar.zst.sig \
  lithos-plymouth-theme-0.2.0-1-any.pkg.tar.zst \
  lithos-plymouth-theme-0.2.0-1-any.pkg.tar.zst.sig \
  lithos-desktop-kde-0.2.0-1-any.pkg.tar.zst \
  lithos-desktop-kde-0.2.0-1-any.pkg.tar.zst.sig \
  lithos-mirrorlist-0.2.0-1-any.pkg.tar.zst \
  lithos-mirrorlist-0.2.0-1-any.pkg.tar.zst.sig; do
  gh release delete-asset "$TAG" "$f" --yes --repo "$REPO"
done

gh release view "$TAG" --repo "$REPO" \
  --json assets --jq '.assets[].name' | sort
```

The final release listing should contain 22 flat assets: 12 new `0.2.0-2`
package/signature files, 6 unchanged `0.2.0-1`/`1.0.0-1` package/signature
files, and 4 metadata/signature files.

### 4. Build ISOs and run QEMU BIOS + UEFI smoke tests

`make build` uses `scripts/build-iso.sh` (disposable public-only build keyring)
and needs no host pacman-key import or production private key. The smoke script
checks live keyring state, all nine `[lithos]` packages and their `0.2.0-2`
versions, `[lithos]` pacman config, package provenance with `pacman -Qo` for
branded files, exclusion of live-only files from package ownership,
`showLiveHint=true` in live-only `theme.conf.user`, no failed systemd units,
and live `pacman -Syu` sync against the signed `[lithos]` repository.

```bash
make build VARIANT=minimal \
  KERNEL_PARAMS="quiet splash cow_spacesize=50% console=ttyS0"
make iso-info
scripts/qemu-smoke.sh bios
scripts/qemu-smoke.sh efi

# Build the full variant separately to keep the minimal ISO in out/.
make build VARIANT=full OUT_DIR=out/full \
  KERNEL_PARAMS="quiet splash cow_spacesize=50% console=ttyS0"
scripts/qemu-smoke.sh bios out/full/lithos-0.2.0-x86_64.iso
scripts/qemu-smoke.sh efi out/full/lithos-0.2.0-x86_64.iso

# Optional: capture SDDM screenshots while running the serial smoke tests.
SMOKE_SCREENDUMP_DIR=/tmp/lithos-sddm-bios scripts/qemu-smoke.sh bios
SMOKE_SCREENDUMP_DIR=/tmp/lithos-sddm-efi scripts/qemu-smoke.sh efi
```

Both variants passed all 22 checks in BIOS and UEFI modes on 2026-12-29. Also
record manual visual confirmation of GRUB, Plymouth (normal boot and
password-dialog hiding), SDDM, and Plasma `LithosRivenCrest` if performing the
full visual pass.

### 5. Record evidence and custody verification

Release evidence (command output, fingerprint, package versions, QEMU results,
and remaining follow-ups) was recorded in this checklist on 2026-12-29.
Offline secret-key/revocation custody verification remains pending before
production signing and is intentionally still unchecked above.
