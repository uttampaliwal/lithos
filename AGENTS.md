# AGENTS.md — Lithos Operating Manual & Rules

This file is the **single source of truth** for AI coding agents and human contributors working in this repository. Read this file completely before modifying any file.

> **Two-Project Boundary**:
> - **This repository (`lithos`)** is **Lithos Linux**, a serious, EndeavourOS/CachyOS-grade Arch Linux-based desktop distribution built with `archiso`, signed custom `pacman` packages, and a real installer.
> - **The future from-scratch Rust OS** belongs in a **separate repository** (do **not** mix kernel crates, OS images, or `no_std` experiments into this repo). See [docs/RUST_OS_BRIDGE.md](docs/RUST_OS_BRIDGE.md).

---

## 1. Quick Orientation

| Fact | Value |
|------|-------|
| Project | Lithos Linux (x86_64 rolling release, `ID=lithos`, `ID_LIKE=arch`) |
| Current stage | **Phase 0 / Alpha 0.2.0 live ISO + Phase 1 Batch 1A/1B + Phase 1C cutover implemented in-tree + Phase 2 installer design** — BIOS/UEFI boot, SDDM + Plasma 6 Wayland, `lithpkg`, stock `archinstall` launcher, eleven local PKGBUILDs (the nine published Phase 1C packages `lithpkg`, `lithos-branding`, `lithos-skel`, `lithos-sddm-theme`, `lithos-plymouth-theme`, `lithos-desktop-kde`, `lithos-hooks`, `lithos-mirrorlist`, `lithos-keyring` public keyring, plus pre-publication `lithos-calamares` and `lithos-calamares-config`) with canonical shared assets in `packages/` and a live-only 13-file `iso/airootfs/` allowlist; signed GitHub Releases `[lithos]` repository wired into build/live pacman configs; `scripts/build-iso.sh` + `scripts/prepare-build-keyring.sh` build with a disposable public-only keyring; `scripts/repo-build.sh` (dependency-ordered `--dry-run` and `-I` injection), `scripts/repo-publish-check.sh`, and `scripts/package-smoke.sh` (`--local` CI smoke with throwaway key). Signed release refresh complete (2026-12-29): GitHub Releases `repo-x86_64` serves 22 assets with the six `0.2.0-2` packages plus three unchanged baseline packages; minimal and full serial ISOs built and passed QEMU BIOS/UEFI smoke tests (22/22 checks each, including no failed systemd units and live `pacman -Syu` syncing `[lithos]`), with SDDM screendumps confirming Riven Crest + live hint for both variants. Pending: offline secret-key/revocation backup custody verification, full Plasma user-session login/manual GRUB/Plymouth visual checks, and open follow-up checks in `docs/PHASE1C_CHECKLIST.md` (including archive-level namcap findings; `lithos-branding` `hicolor-icon-theme` dependency fixed in-tree as `pkgrel=3`, not yet rebuilt/signed/republished). Phase 2A installer foundation is implemented in-tree under `installer/calamares/` (selected-username validation/reservation, Offline default/Online policy, Btrfs/ext4/LUKS2 layout + fstab/crypttab/initramfs/cmdline rendering, firewalld zone XML, opt-in `paru`, fail-closed cleanup/`lithos_verify`, Calamares job wrappers, `users.conf`/`removeuser.conf`, standalone CLIs, branding/settings, offline pytest coverage). The only `iso/` edit is adding `firewalld` to `iso/packages.x86_64.minimal`; no ISO has been rebuilt since. Calamares availability was checked (absent from official Arch repos); Phase 2B-1 package sources for pinned upstream `v3.3.14` (`lithos-calamares` and `lithos-calamares-config`) are implemented in-tree but pre-publication, with clean-chroot build/sign/publish, live ISO wiring, ISO rebuild, and QEMU install tests still pending (see `docs/CALAMARES_PACKAGING.md`). |
| Target stage | **EndeavourOS / CachyOS-grade daily-driver distro** — signed `[lithos]` repo, PKGBUILD-first packages, Calamares installer, Btrfs + snapshots, Welcome/Assistant tools, hardware/GPU handling, automated CI/signing/QEMU smoke tests |
| License | `GPL-3.0-only` |
| Canonical docs index | [docs/README.md](docs/README.md) |
| Build host requirement | Arch Linux x86_64, non-root user (`mkarchiso` uses user namespaces), ~20 GiB free on non-tmpfs `WORK_DIR` (`/var/tmp/lithos-work`) |

### Documentation Map (Read What Matches Your Task)

| Task | Read first |
|------|------------|
| Roadmap, milestones, what comes next | [docs/ROADMAP.md](docs/ROADMAP.md) |
| Repo layout, current bugs, target monorepo, subsystem design | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| Why a decision was made (don't re-litigate silently) | [docs/DECISIONS.md](docs/DECISIONS.md) |
| Coding, packaging, security, shell/Python/QML, commit standards | [docs/STANDARDS.md](docs/STANDARDS.md) |
| Phase 2 installer design and Phase 2A foundation status (Calamares, Btrfs/LUKS2, cleanup/verify checks) | [docs/INSTALLER_DESIGN.md](docs/INSTALLER_DESIGN.md), [installer/README.md](installer/README.md) |
| Calamares availability, pinned upstream build plan, packaging gates | [docs/CALAMARES_PACKAGING.md](docs/CALAMARES_PACKAGING.md) |
| Phase 1C switchover checklists (source flip, clean-chroot repo deps, `[lithos]` ISO wiring) | [docs/PHASE1C_CHECKLIST.md](docs/PHASE1C_CHECKLIST.md) |
| AI workflow, prompt patterns, verification matrix | [docs/AI_GUIDE.md](docs/AI_GUIDE.md) |
| Future from-scratch Rust OS roadmap (separate project) | [docs/RUST_OS_BRIDGE.md](docs/RUST_OS_BRIDGE.md) |
| Current build/live/test instructions | [docs/building.md](docs/building.md), [docs/live-environment.md](docs/live-environment.md), [docs/testing.md](docs/testing.md) |
| Security policy & key handling | [SECURITY.md](SECURITY.md) |
| Contributor workflow | [CONTRIBUTING.md](CONTRIBUTING.md) |

---

## 2. Current Reality vs. Target State

**Always check the live repository before assuming target directories exist.**

- **Current layout (monorepo)**: `iso/` (archiso profile: `profiledef.sh`, `pacman.conf` with `[lithos]`, `packages.x86_64.minimal`, `packages.x86_64`, live-only `airootfs/`, `grub/`, `syslinux/`), `packages/` (nine published Phase 1C package dirs plus pre-publication `lithos-calamares` and `lithos-calamares-config`; `lithpkg/lithpkg.py` and the config package's top-level canonical-source links are the only allowed package symlinks), `installer/calamares/` (Phase 2A core under `modules/lithos_installer/`, Calamares job wrappers `modules/lithos_{postinstall,verify}/`, `modules/users.conf`, `modules/removeuser.conf`, standalone CLIs, `settings.conf`, branding, `installer/README.md`), `tools/lithpkg/lithpkg.py`, `scripts/{build-iso.sh,prepare-build-keyring.sh,qemu-smoke.sh,repo-build.sh,repo-publish-check.sh,package-smoke.sh,setup-host.sh}`, root `setup.sh` wrapper, `tests/unit/{conftest.py,installer_test_support.py,test_{lithpkg,repo_build,repo_publish_check,lithos_hooks,lithos_keyring,calamares_packaging}.py,test_installer_{accounts,modes,layout,firewall,cleanup,verify,wrappers}.py}`, `Makefile`, `docs/` (including `docs/INSTALLER_DESIGN.md`, `docs/CALAMARES_PACKAGING.md`, and `docs/PHASE1C_CHECKLIST.md`).
- **Planned subsystems (Phase 1C closeout–2+)**: offline signing-key/revocation custody verification, full Plasma-login/manual visual checks, external ISO hosting plan, remaining `packages/` PKGBUILDs beyond the two pre-publication Calamares packages, Phase 2B-2 clean-chroot publication/live ISO wiring/partition+Online execution/QEMU install tests, `configs/` (shared base config templates), plus future `tools/` apps (`lithos-welcome`, `lithos-assistant`, `lithos-doctor`) and `tests/{integration,qemu}` helpers. Local repo output lives in gitignored `build/`.
- See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#4-target-monorepo-structure--migration-plan) for the monorepo layout details.

### Active Uncommitted / In-Flight Build Guardrail

Before running `make build`, `make clean`, or moving profile files:
1. Check `git status` and check whether `/var/tmp/lithos-work` is actively being written to.
2. **Never** move, delete, or overwrite `out/`, `/var/tmp/lithos-work`, or profile files while an `mkarchiso` / `mksquashfs` build is running.
3. Never delete `out.old/` without explicit user confirmation (it may hold root/subuid-owned reference ISOs).

---

## 3. Non-Negotiable Engineering Rules

### 3.1 Honesty & Verification
1. **Never fabricate features, package names, repo URLs, flags, or test results.**
   - Verify Arch package names against configured repos (`pacman --config iso/pacman.conf -Si <pkg>` or `make check-packages`).
   - Do not claim an ISO boots on physical hardware, supports Secure Boot, persists changes, or installs Lithos branding until you actually implement and verify it.
2. **If a format or capability is unsupported, fail explicitly with a helpful message** (as `lithpkg` does for `.deb`, `.rpm`, `.lpk`, `.snap`).
3. **Update docs in the same change** whenever behavior, credentials, commands, packages, or directory layout changes.

### 3.2 PKGBUILD-First & Single Source of Truth
1. **No new sprawling blobs in `iso/airootfs/` for features that belong on the installed system.**
   - Target rule (enforced starting Phase 1): branding, themes, skel dotfiles, `lithpkg`, hooks, mirrorlists, keyring, welcome app, and installer configs live in `packages/` as proper Arch `PKGBUILD`s and are installed into **both** the live ISO and target disk via `[lithos]` pacman repo.
   - The Phase 1C canonical flip is in place: branding, wallpapers, skel dotfiles, SDDM/Plymouth themes, Look-and-Feel assets, hooks, mirrorlist, keyring, and `lithpkg` live canonically under `packages/` as regular files (except the intentional `packages/lithpkg/lithpkg.py` symlink into `tools/lithpkg/`). Both ISO variants install all nine packages from the signed `[lithos]` repository; `iso/airootfs/` is restricted to the documented live-only allowlist (live credentials/sudoers, live pacman config/mirrorlist/hook, `pacman-init` + tmpfs keyring mount, archiso mkinitcpio hook, live SDDM/Plymouth config and `theme.conf.user`, `customize_airootfs.sh`, and `lithos-install`). Do not add duplicate or symlinked installed-system copies back into `iso/airootfs/`. Follow [docs/PHASE1C_CHECKLIST.md](docs/PHASE1C_CHECKLIST.md) for recorded verification evidence and remaining follow-ups.
2. **Live-only files must stay strictly live-only** and MUST never leak onto installed systems:
   - Passwordless sudo (`/etc/sudoers.d/lithos`: `%wheel ALL=(ALL:ALL) NOPASSWD: ALL`)
   - Default live user (`lithos` / `lithos`) and live root password (`root` / `lithos`)
   - `pacman-init.service` and `etc-pacman.d-gnupg.mount` (tmpfs keyring)
   - `mkinitcpio` `archiso` / `archiso_loop_mnt` hooks
   - SDDM live-credential hint banner
3. **No unverified file duplication**: `tools/lithpkg/lithpkg.py` is the single canonical `lithpkg` implementation; `packages/lithpkg/lithpkg.py` is an intentional relative symlink to it and the package installs `/usr/bin/lithpkg`. There is no live `iso/airootfs/usr/local/bin/lithpkg` copy. Do not duplicate package source contents or add package symlinks into `iso/airootfs/`; `make check` enforces the allowed package symlinks and their targets. Phase 2A installer sources live canonically under `installer/calamares/`; `packages/lithos-calamares-config` uses reviewed package-local symlinks into that tree and must not maintain duplicate copies.

### 3.3 Security & Credentials
1. **Never commit private GPG keys, Secure Boot private keys, signing tokens, SSH keys, API keys, or user passwords** (the only allowed plaintext password in git is the documented live ISO credential `lithos` / `lithos`).
2. **Never weaken pacman signature verification** in production configs.
   - `SigLevel = Required DatabaseOptional` is mandatory for remote repos.
   - Use `LocalFileSigLevel = Optional` for local package files; never ship `TrustAll` in live or installed pacman configs.
3. **Never add `--overwrite '*'` by default**, disable TLS verification (`curl -k`, HTTP mirrors), or run unreviewed remote `curl | sh` scripts.
4. **Never add `NOPASSWD: ALL` to installed systems.** Installed users get standard `%wheel ALL=(ALL:ALL) ALL`.
5. **No arbitrary AUR execution during ISO build.** Official Arch repos + signed `[lithos]` repo only for ISO builds. AUR access on installed systems is opt-in (via documented helper or `makepkg`).

### 3.4 Shell, Python, QML & Config Quality
- **Bash**: `#!/usr/bin/env bash`, `set -euo pipefail`, quote all variable expansions (`"$var"`), pass `bash -n` and `shellcheck` (when installed).
- **Python**: Python 3.11+ style, type annotations, stdlib-first for core tools (`lithpkg`, build scripts), no bare `except:`, unit tests for pure logic.
- **QML / SDDM**: Qt6-compatible QML (`Theme-API=2.0`, `QtVersion=6`), must pass `qmllint`. Never hardcode broken font/asset paths.
- **JSON / TOML / INI / YAML**: Validate syntax! (For example, `.config/micro/settings.json` must remain valid flat JSON; CI validates all JSON/TOML and the Calamares `settings.conf`/`users.conf`/`removeuser.conf`/`branding.desc`/`module.desc` YAML descriptors. `make check` parses installer YAML when PyYAML is installed; CI installs `python-yaml`.)
- **Environment variables in `.bashrc`**: Never force `QT_QPA_PLATFORM=wayland`, `GDK_BACKEND=wayland`, or `XDG_CURRENT_DESKTOP=KDE` globally inside shell rc files — they break X11 apps, SSH, and alternative desktops/WMs. Put session env in proper session/display-manager files.
- **Never hardcode username `lithos` in shared skel** (`PS1` must use `\u@\h`, not `lithos@\h`).

### 3.5 Scope & Git Hygiene
- Make **minimal, coherent, reviewable changes** aligned with the active milestone in [docs/ROADMAP.md](docs/ROADMAP.md).
- Do not refactor unrelated modules unless fixing an active bug or executing an approved migration phase.
- Use Conventional Commits (`feat(installer): ...`, `fix(skel): ...`, `docs(roadmap): ...`, `chore(ci): ...`, `build(iso): ...`).
- Never force-push `master`/`main` or rewrite published history.
- Keep `LICENSE` (`GPL-3.0-only`) intact and include proper SPDX/license headers in new packages and tools.

---

## 4. Standard Commands (Current Repo Layout)

```bash
# 1. Install build & test dependencies on Arch host (wrapper for scripts/setup-host.sh)
./setup.sh

# 2. Static validation (shell, Python AST/ruff, installer YAML, PKGBUILD/.SRCINFO,
#    version sync, GRUB, QML, package lists, symlink isolation, pacman signature
#    policy/[lithos] wiring, optional shellcheck/namcap/unit tests)
make check
make test-unit
# Installer-only offline tests (no root or Calamares):
pytest -q tests/unit/test_installer_*.py

# 3. Verify every non-local package exists in official Arch repos (needs synced host pacman db)
make check-packages

# 4. Build local packages into build/repo/x86_64 (--local uses `makepkg --nodeps`
#    to avoid sudo on hosts missing runtime dependencies; default prefers clean
#    chroot via devtools when extra-x86_64-build is installed)
make repo-build REPO_ARGS=--local
scripts/repo-build.sh --help
# Inspect dependency order and clean-chroot -I arguments without building:
scripts/repo-build.sh --dry-run
# Regenerate .SRCINFO only when requested:
scripts/repo-build.sh --local --srcinfo

# 4b. Publication preflight (Phase 1C): pass a staging directory of dereferenced
#     regular files plus the pinned signer fingerprint (--gpg-key or
#     LITHOS_GPG_KEY); enforces real flat .db/.files/.sig files, pinned valid
#     signatures, bidirectional DB/archive consistency, and < 2 GiB assets
scripts/repo-publish-check.sh --help
scripts/repo-publish-check.sh --repo-dir build/publish --gpg-key <FINGERPRINT>

# 4c. End-to-end local package smoke (throwaway temp GPG key, cp -L staging,
#     pinned publish preflight; key discarded, never committed). In a minimal
#     CI container without Qt/KF build deps, skip the heavy C++ package.
scripts/package-smoke.sh --skip lithos-calamares
#     On a fully populated build host: scripts/package-smoke.sh

# 4d. Build-only public keyring helper (Arch + Lithos public keys; ephemeral local
#     pacman master key; no production signing key required)
scripts/prepare-build-keyring.sh --help

# 5. Build ISO (non-root; default VARIANT=minimal; delegates to scripts/build-iso.sh
#    with a disposable build-only keyring and mkarchiso -C)
make build VARIANT=minimal
make build VARIANT=full

# 6. Inspect built ISO & checksum
make iso-info

# 7. Boot tests in QEMU
make test-bios
make test-efi

# 8. Automated headless serial smoke test (ISO must include console=ttyS0)
make build KERNEL_PARAMS="quiet splash cow_spacesize=50% console=ttyS0"
scripts/qemu-smoke.sh bios
scripts/qemu-smoke.sh efi
```

> Never run `make build` (or `makepkg`/`repo-build.sh`) as `root`; normal builds run unprivileged via `unshare` (clean-chroot `repo-build.sh` uses `sudo` to manage devtools chroots). Signing packages requires setting `LITHOS_GPG_KEY`; without it `repo-build.sh` produces an unsigned local-development-only repo. Builds and verification must not require the maintainer's private signing key: `scripts/build-iso.sh` uses only public Arch/Lithos keys from a disposable build-only keyring. Local `--local` builds skip dependency checks and do not install missing dependencies; clean-chroot builds are authoritative for dependency validation and the maintainer has already signed/published a baseline repository to GitHub Releases `repo-x86_64` (pinned master fingerprint `A47983A166F45DCE40B4F1023275A3B627D50F47`).

---

## 5. Remaining Known Architectural Gaps (Tracked Backlog)

The config audit bugs from [docs/ARCHITECTURE.md §2](docs/ARCHITECTURE.md#2-current-state-audit--concrete-bugs-found) are fixed in `0.2.0` (see the status column there). Remaining items:

1. Phase 1C code, repo layout, and the combined Riven Crest release train are in place: live-only `iso/airootfs/` allowlist, canonical package sources, `[lithos]` wired into build/live pacman configs, active GitHub Releases mirrorlist, disposable build-only keyring, and the maintainer-signed `repo-x86_64` release refreshed on 2026-12-29 with exactly 22 assets (six `0.2.0-2` packages + three unchanged baseline packages + metadata/signatures; obsolete `0.2.0-1` assets removed). The refreshed metadata matches staged preflight bytes, signatures validate against the pinned master fingerprint, and both the minimal and full serial ISOs built and passed the 22-check QEMU BIOS and UEFI smoke tests (including no failed systemd units and live `pacman -Syu` syncing `[lithos]`) with Riven Crest SDDM + live hint confirmed in screendumps for both variants. Remaining: verify offline secret-key/revocation custody, complete the manual full visual pass (GRUB, Plymouth password-dialog hiding, full Plasma login), and follow up on archive-level `namcap` findings (`lithos-branding` hicolor-icon-theme dependency) recorded in `docs/PHASE1C_CHECKLIST.md`.
2. Stock `archinstall` is still the live ISO installer (`lithos-install`) and installs plain Arch without Lithos branding, themes, `[lithos]`, or `lithpkg`. Phase 2A implements the offline-tested installer foundation under `installer/calamares/` (selected-username validation/reservation, core modes/layout/firewall logic, fail-closed cleanup, `lithos_verify`, Calamares job wrappers, `settings.conf`/`users.conf`/`removeuser.conf`/branding, standalone CLIs). Phase 2B-1 adds pre-publication `packages/lithos-calamares/` and `packages/lithos-calamares-config/`; they are not in ISO package lists. The only `iso/` package-list edit is adding `firewalld` to `iso/packages.x86_64.minimal`; no ISO has been rebuilt since. Calamares is absent from official Arch repositories; the pinned `v3.3.14` package details and clean-chroot gates are in `docs/CALAMARES_PACKAGING.md`. Clean-chroot build/sign/publish, live ISO wiring, ISO rebuild, partition/Online execution, and QEMU install verification remain Phase 2B-2.
3. `packages/` holds eleven local PKGBUILD directories: nine published Phase 1C packages with canonical regular source files (except the reviewed `lithpkg` symlink) and two pre-publication Calamares packages whose config package uses reviewed canonical-source symlinks. `lithos-keyring` contains public key material only (no private keys/revocation certificates). Verifying secure offline backup/custody of the master secret key and revocation certificate remains maintainer-pending. `lithos-branding` has an in-tree `0.2.0-3` dependency fix (`hicolor-icon-theme`) with regenerated `.SRCINFO`; it has not been rebuilt, signed, or republished to `[lithos]`. Additional Phase 1 packages/PKGBUILDs and `configs/` shared templates are not yet implemented.
4. Verification gaps on the current host: `pytest`, `shellcheck`, `namcap`, and `ruff` are not globally installed, though validation was run with a temporary QA toolchain (including a static ShellCheck binary) and CI (`make check`, `make test-unit`, `make check-packages`, `ruff`, `shellcheck`, `qmllint`, `grub-script-check`, `namcap PKGBUILD`) plus refreshed-QEMU smoke; CI runs `scripts/package-smoke.sh --skip lithos-calamares`. Phase 2A/2B-1 installer and package tests run offline without root or Calamares (full `tests/unit` suite `302 passed` on 2026-12-31 with the temporary QA virtualenv; CI installs `python-yaml` and runs all installer YAML parsing tests). The lightweight package smoke (`--skip lithos-calamares`) passed on 2026-12-31: 10 packages built/signed/staged and 12 assets/signatures passed publication preflight. An unsigned targeted `extra-x86_64-build` run for `lithos-branding`, `lithos-calamares`, and `lithos-calamares-config` succeeded on 2027-01-02; archive `namcap` errors from that first build were fixed in-tree (`hicolor-icon-theme` dependency, branding-owned Calamares image symlinks, and `!debug` for the flat repo), but the final signed rebuild from the updated commit and publication preflight remain pending. The maintainer previously completed the baseline all-nine and refreshed six-package `0.2.0-2` signed clean-chroot rebuilds, and `repo-publish-check.sh` passed with pinned master fingerprint `A47983A166F45DCE40B4F1023275A3B627D50F47`. Archive-level namcap still reports pre-existing warnings including the `lithos-branding` `hicolor-icon-theme` dependency, now fixed in-tree (`0.2.0-3`) pending clean-chroot rebuild/republish; recorded in `docs/PHASE1C_CHECKLIST.md`.
5. `out.old/lithos-1.0.0-x86_64.iso` remains untouched pending explicit user confirmation before deletion.

---

## 6. Definition of Done (Every PR / AI Task)

Before concluding any change:
- [ ] `make check` and `make test-unit` pass, CI `shellcheck` passes for scripts, and `namcap`/`makepkg --printsrcinfo` pass as applicable.
- [ ] If packages changed: `make check-packages` passes or package availability is explicitly noted as unverified (with reason).
- [ ] If boot/SDDM/Plymouth/installer/desktop changed: QEMU BIOS + UEFI test plan executed or explicitly listed as pending user verification.
- [ ] Docs and roadmap checklists updated honestly (no aspirational `[x]`).
- [ ] `git diff` reviewed: no accidental secrets, leftover temp files, or unintended edits to unrelated files.
- [ ] Report clearly states: what changed, what was verified, what was NOT verified, and any follow-up risks.
