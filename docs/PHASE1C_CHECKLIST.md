# Phase 1C Switchover Checklist

**Status: Implementation complete in-tree; final maintainer signing/republish
and ISO/QEMU verification pending.** The canonical-source flip, live-only
`iso/airootfs/` allowlist, active HTTPS `lithos-mirrorlist`, `[lithos]`
build/live pacman wiring, package-list coverage, and disposable build-only
keyring are implemented and statically validated. The maintainer has published
a signed clean-chroot baseline repository to GitHub Releases `repo-x86_64`
(including `lithos-mirrorlist` `0.2.0-1`), but the combined Phase 1C + Riven
Crest release train (`lithos-mirrorlist` and the five rebranded packages at
`0.2.0-2`) still needs a maintainer signed clean-chroot rebuild/republish, and
both ISO variants still need refreshed-repo builds plus QEMU BIOS/UEFI
verification. Do not check off an item until the listed command or test passes
and record the evidence here or in the PR.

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
- [x] Real HTTPS hosting for repository metadata/packages exists and its URL
      shape matches the published files (GitHub Releases flat filenames per
      ADR-0013, or a nested mirror layout). No placeholder URL, HTTP-only
      mirror, or local `file://` path is committed to production config.
      - Evidence (2026-12-28): `uttampaliwal/lithos` is public; tag
        `repo-x86_64` hosts the signed baseline packages and flat
        `lithos.db`/`lithos.files` metadata plus 11 signatures (22 assets total)
        under `https://github.com/uttampaliwal/lithos/releases/download/repo-x86_64`;
        anonymous GET of `.../repo-x86_64/lithos.db` returns HTTP 200 and the
        flat URL shape matches `lithos-mirrorlist` and the explicit build-time
        server in `iso/pacman.conf`. The release still serves the old
        `lithos-mirrorlist-0.2.0-1` until the refreshed `0.2.0-2` assets are
        uploaded.
- [x] `packages/lithos-mirrorlist/lithos-mirrorlist` contains real active
      HTTPS `Server` lines for the hosting layout, remains in `backup=()`,
      and rebuilds cleanly.
      - Evidence (2026-12-28): `0.2.0-2` ships active
        `Server = https://github.com/uttampaliwal/lithos/releases/download/repo-x86_64`,
        remains in `backup=()`, `sha256sums` is
        `911d27e7b109dafd8f4cd5633ce28684fc236284a597b5498fc7a4a9e3fa1312`,
        `.SRCINFO` is updated, and `scripts/package-smoke.sh` built
        `lithos-mirrorlist-0.2.0-2` locally. Maintainer signed clean-chroot
        rebuild/republish is tracked below.
- [ ] A full signed build passes `scripts/repo-build.sh --clean-chroot` and
      `scripts/repo-publish-check.sh --repo-dir <flat-staging> --gpg-key
      <fingerprint>` using a staging directory of real regular files (`cp -L`).
      The staging directory has no symlinks, no raw `lithos.db.tar.*` /
      `lithos.files.tar.*` duplicates, no orphaned/missing signatures, and no
      asset `>= 2 GiB`.
      - Progress (2026-12-28): the maintainer completed an authoritative signed
        clean-chroot build of all nine baseline packages plus signed
        `lithos.db`/`lithos.files`; `build/publish/` contains 11 regular assets
        and 11 signatures (no symlinks or raw `.tar.*`), and
        `scripts/repo-publish-check.sh` passed with pinned master fingerprint
        `A47983A166F45DCE40B4F1023275A3B627D50F47`. `scripts/package-smoke.sh`
        and CI also cover the `--local` build, throwaway-key signing
        (temporary `GNUPGHOME`, discarded), `cp -L` flat staging, and pinned
        preflight for the current tree including `lithos-mirrorlist-0.2.0-2`.
        Still pending: the maintainer must repeat the signed clean-chroot
        rebuild, regenerated metadata, and publication preflight for the
        combined Phase 1C + Riven Crest release train (`lithos-mirrorlist` plus
        the five rebranded packages at `0.2.0-2`), upload the flat assets to
        `repo-x86_64`, and delete the obsolete `0.2.0-1` archives/signatures for
        those six updated packages.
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
        `lithos-mirrorlist-0.2.0-2`; the maintainer must rebuild archives for
        the refresh.
- [x] `find iso/airootfs` matches the documented live-only allowlist; every
      shared branding/theme/skel/tool asset is absent from `iso/airootfs/`.
      - Evidence (2026-12-28): 13 files listed above; no shared theme, skel,
        wallpaper, or `lithpkg` assets remain in `iso/airootfs/`.
- [ ] `make check`, `make test-unit`, `scripts/repo-build.sh --local`, and
      `namcap` on every built archive pass.
      - Progress (2026-12-28): `make check` and
        `scripts/repo-build.sh --dry-run` pass on this host; `make
        check-packages` passes (non-local packages only); `scripts/package-smoke.sh`
        passes all nine local builds, ephemeral signing, flat staging, and
        publish preflight. This host lacks `pytest`, `shellcheck`, `namcap`,
        and `ruff`, so `make test-unit`, optional shellcheck/namcap, and ruff
        formatting/lint verification must run in CI or on a host with those
        tools installed (CI baseline passed Static Checks and Package
        Repository Smoke; rerun on this change).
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
signed clean-chroot build of all nine packages was completed by the maintainer;
real `extra-x86_64-build` execution for the updated `0.2.0-2` packages remains
pending on a host with working sudo/devtools chroot access.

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
      - Progress (2026-12-28): maintainer completed a signed clean-chroot build
        of all nine baseline packages and published them to `repo-x86_64`; this
        host does not have working sudo/devtools chroot access, so the
        refreshed combined Phase 1C + Riven Crest `0.2.0-2` builds and
        standalone `lithos-desktop-kde` check remain pending.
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
keyring. Final verification awaits the maintainer's refreshed signed
repository containing `lithos-mirrorlist` `0.2.0-2`.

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
        Phase 2 installer work.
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

- [ ] Build a signed staging repo with the real signing workflow, stage flat
      files, and pass `scripts/repo-publish-check.sh` with the pinned
      fingerprint.
      - Progress (2026-12-28): baseline signed clean-chroot repo passed
        (`11 assets and 11 signatures validated`; pinned master fingerprint
        `A47983A166F45DCE40B4F1023275A3B627D50F47`) and was uploaded to
        `repo-x86_64`; refreshed staging including `lithos-mirrorlist-0.2.0-2`
        and the five rebranded `0.2.0-2` packages, plus removal of their obsolete
        `0.2.0-1` assets, remain pending.
- [ ] `scripts/repo-build.sh --clean-chroot` passes for all packages.
      - Progress (2026-12-28): maintainer baseline passed for all nine
        packages; refreshed rebuild of the combined Phase 1C + Riven Crest
        release train remains pending.
- [ ] `make check`, `make test-unit`, `make check-packages`, `shellcheck`,
      `namcap`, and `grub-script-check`/`qmllint` pass.
      - Progress (2026-12-28): on this host `make check`,
        `make check-packages`, `scripts/repo-build.sh --dry-run`, and
        `scripts/package-smoke.sh` pass; `grub-script-check`/`qmllint` checks
        run as part of `make check` when available. `pytest`, `shellcheck`,
        `namcap`, and `ruff` are not installed locally; CI must run them.
- [ ] Build both `VARIANT=minimal` and `VARIANT=full` ISOs. Confirm
      `mkarchiso` installs `[lithos]` packages with verified signatures (and
      fails on an unsigned/tampered test repo).
      - Progress (2026-12-28): build wiring and build-only keyring negative
        signature probes are implemented; actual ISO builds await the refreshed
        signed repository metadata containing the combined `0.2.0-2` package
        set.
- [ ] Inspect the live root: `pacman -Qo` resolves every Lithos-owned asset
      to a package; `/usr/bin/lithpkg` exists; no duplicate loose
      `/usr/share/lithos/...` overlay copies remain; live-only
      `theme.conf.user`, live sudoers, `pacman-init.service`, and archiso
      mkinitcpio hooks are present only in the live ISO, not in installed
      package payloads.
      - Progress (2026-12-28): package archive listings and static checks
        confirm payload separation; `scripts/qemu-smoke.sh` now runs live
        `pacman -Qo`, keyring, package-list, `[lithos]` config/mirrorlist, and
        `/usr/bin/lithpkg` assertions; execution awaits a refreshed ISO.
- [ ] Run QEMU BIOS and UEFI smoke tests (`scripts/qemu-smoke.sh bios` and
      `scripts/qemu-smoke.sh efi`) with serial assertions for successful boot,
      SDDM/Plasma readiness, and no failed units; verify `pacman -Syu` works in
      the live environment with `[lithos]` enabled.
      - Progress (2026-12-28): smoke script extended with live `[lithos]`
        checks; not yet run against a refreshed ISO.
- [x] Record what was verified and what remains pending (for example real
      hardware/Secure Boot) honestly in the PR and roadmap. (This checklist and
      the current docs record exact evidence and pending items.)

## Maintainer steps to finish Phase 1C verification

The combined Phase 1C + Riven Crest release train contains `lithos-mirrorlist`
`0.2.0-2` and the five rebranded packages (`lithos-branding`, `lithos-skel`,
`lithos-sddm-theme`, `lithos-plymouth-theme`, `lithos-desktop-kde`) at `0.2.0-2`,
so one signed rebuild/republish and ISO/QEMU pass verifies both changes.

1. On the signed clean-chroot host with the offline GPG keyring available and
   `LITHOS_GPG_KEY` set to the pinned master/signing fingerprint, rebuild all
   packages into a fresh repository directory. Always start clean: `repo-add`
   replaces database entries but does not delete obsolete `0.2.0-1` archives, so
   remove `build/repo/x86_64` (or at least the old mirrorlist and rebranded
   package archives/signatures) first. Then regenerate `lithos.db`/`lithos.files`:

   ```bash
   rm -rf build/repo/x86_64 build/publish
   LITHOS_GPG_KEY=<fingerprint> scripts/repo-build.sh --clean-chroot
   ```
2. Stage dereferenced regular files with `cp -L` into an empty `build/publish/`
   (do not include symlinks or raw `.tar.*` metadata) and run
   `scripts/repo-publish-check.sh --repo-dir build/publish --gpg-key <fingerprint>`.
3. Upload all flat assets and signatures to GitHub Releases tag `repo-x86_64`,
   then delete the obsolete `0.2.0-1` archive and `.sig` assets for
   `lithos-mirrorlist`, `lithos-branding`, `lithos-skel`, `lithos-sddm-theme`,
   `lithos-plymouth-theme`, and `lithos-desktop-kde` from that release.
4. Build serial-enabled `minimal` and `full` ISOs with `make build` (which uses
   `scripts/build-iso.sh` and the disposable public-only keyring) and run
   `scripts/qemu-smoke.sh bios` and `scripts/qemu-smoke.sh efi`.
5. Verify offline secret-key/revocation custody and update this checklist with
   command output, fingerprint, versions, and pass/fail evidence.
