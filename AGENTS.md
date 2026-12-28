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
| Current stage | **Phase 0 / Alpha 0.2.0 live ISO + Phase 1 Batch 1A/1B + Phase 1C prep local package pipeline + Phase 2 installer design** — BIOS/UEFI boot, SDDM + Plasma 6 Wayland, `lithpkg`, stock `archinstall` launcher, nine local PKGBUILDs (`lithpkg`, `lithos-branding`, `lithos-skel`, `lithos-sddm-theme`, `lithos-plymouth-theme`, `lithos-desktop-kde`, `lithos-hooks`, `lithos-mirrorlist`, `lithos-keyring` public keyring) + dependency-ordered `scripts/repo-build.sh` (with `--dry-run` and local dependency `-I` injection) + `scripts/repo-publish-check.sh` + `scripts/package-smoke.sh` (unprivileged CI build/sign/stage/preflight smoke with a throwaway temporary key); Phase 2 Calamares design is documented in `docs/INSTALLER_DESIGN.md` (not implemented; real clean-chroot/hosting/offline-key-backup pending; ISO not yet consuming `[lithos]`; Phase 1C checklists in `docs/PHASE1C_CHECKLIST.md`) |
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
| Phase 2 installer design (Calamares, Btrfs/LUKS2, cleanup checks) | [docs/INSTALLER_DESIGN.md](docs/INSTALLER_DESIGN.md) |
| Phase 1C switchover checklists (source flip, clean-chroot repo deps, `[lithos]` ISO wiring) | [docs/PHASE1C_CHECKLIST.md](docs/PHASE1C_CHECKLIST.md) |
| AI workflow, prompt patterns, verification matrix | [docs/AI_GUIDE.md](docs/AI_GUIDE.md) |
| Future from-scratch Rust OS roadmap (separate project) | [docs/RUST_OS_BRIDGE.md](docs/RUST_OS_BRIDGE.md) |
| Current build/live/test instructions | [docs/building.md](docs/building.md), [docs/live-environment.md](docs/live-environment.md), [docs/testing.md](docs/testing.md) |
| Security policy & key handling | [SECURITY.md](SECURITY.md) |
| Contributor workflow | [CONTRIBUTING.md](CONTRIBUTING.md) |

---

## 2. Current Reality vs. Target State

**Always check the live repository before assuming target directories exist.**

- **Current layout (monorepo)**: `iso/` (archiso profile: `profiledef.sh`, `pacman.conf`, `packages.x86_64.minimal`, `packages.x86_64`, `airootfs/`, `grub/`, `syslinux/`), `packages/` (`lithpkg`, `lithos-branding`, `lithos-skel`, `lithos-sddm-theme`, `lithos-plymouth-theme`, `lithos-desktop-kde`, `lithos-hooks`, `lithos-mirrorlist`, `lithos-keyring` PKGBUILDs and package-local symlinks), `installer/README.md`, `tools/lithpkg/lithpkg.py`, `scripts/qemu-smoke.sh`, `scripts/repo-build.sh`, `scripts/repo-publish-check.sh`, `scripts/setup-host.sh`, root `setup.sh` wrapper, `tests/unit/test_lithpkg.py`, `tests/unit/test_repo_build.py`, `tests/unit/test_repo_publish_check.py`, `tests/unit/test_lithos_hooks.py`, `tests/unit/test_lithos_keyring.py`, `Makefile`, `docs/` (including `docs/INSTALLER_DESIGN.md` design contract and `docs/PHASE1C_CHECKLIST.md` switchover checklists).
- **Planned subsystems (Phases 1C–2+)**: production signing/offline key custody and hosting, remaining `packages/` PKGBUILDs (`lithos-calamares`, `lithos-calamares-config`, etc.), `installer/calamares/` (Calamares config & modules), `configs/` (shared base config templates), plus future `tools/` apps (`lithos-welcome`, `lithos-assistant`, `lithos-doctor`) and `tests/{integration,qemu}` helpers. Local repo output lives in gitignored `build/`.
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
   - Phase 1 Batch 1A/1B + Phase 1C prep now ships `packages/lithpkg`, `packages/lithos-branding`, `packages/lithos-skel`, `packages/lithos-sddm-theme`, `packages/lithos-plymouth-theme`, `packages/lithos-desktop-kde`, `packages/lithos-hooks`, `packages/lithos-mirrorlist` (placeholder), and `packages/lithos-keyring` (public keyring only; no private key material); the ISO still uses the loose `iso/airootfs/` copies until Phase 1C switches it to `[lithos]`. Do not add duplicate copies inside `packages/` — use package-local symlinks to canonical files and let `repo-build.sh` dereference them in staging. In Phase 1C, flip the canonical direction for shared installed-system assets into `packages/`/`configs/` so `iso/airootfs/` becomes strictly live-only; follow the concrete checklists in [docs/PHASE1C_CHECKLIST.md](docs/PHASE1C_CHECKLIST.md).
2. **Live-only files must stay strictly live-only** and MUST never leak onto installed systems:
   - Passwordless sudo (`/etc/sudoers.d/lithos`: `%wheel ALL=(ALL:ALL) NOPASSWD: ALL`)
   - Default live user (`lithos` / `lithos`) and live root password (`root` / `lithos`)
   - `pacman-init.service` and `etc-pacman.d-gnupg.mount` (tmpfs keyring)
   - `mkinitcpio` `archiso` / `archiso_loop_mnt` hooks
   - SDDM live-credential hint banner
3. **No unverified file duplication**: while `tools/lithpkg/lithpkg.py` is mirrored at `iso/airootfs/usr/local/bin/lithpkg`, always edit `tools/lithpkg/lithpkg.py` and keep them byte-identical (`make check` verifies with `cmp`) until Phase 1C installs `lithpkg` from `[lithos]`. Package sources use symlinks to canonical files; do not copy their contents into `packages/`.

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
- **JSON / TOML / INI**: Validate syntax! (For example, `.config/micro/settings.json` must remain valid flat JSON; CI validates all JSON/TOML.)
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

# 2. Static validation (shell, Python, lithpkg mirror, PKGBUILD/.SRCINFO, version sync, GRUB, QML, duplicate packages, optional shellcheck/namcap/unit tests)
make check
make test-unit

# 3. Verify every package exists in official Arch repos (needs synced host pacman db)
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

# 4c. End-to-end local package smoke (all PKGBUILDs, throwaway temp GPG key,
#     cp -L staging, pinned publish preflight; key discarded, never committed)
scripts/package-smoke.sh

# 5. Build ISO (non-root; default VARIANT=minimal)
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

> Never run `make build` (or `makepkg`/`repo-build.sh`) as `root`; normal builds run unprivileged via `unshare` (clean-chroot `repo-build.sh` uses `sudo` to manage devtools chroots). Signing packages requires setting `LITHOS_GPG_KEY`; without it `repo-build.sh` produces an unsigned local-development-only repo. Local `--local` builds skip dependency checks and do not install missing dependencies; clean-chroot builds are authoritative for dependency validation.

---

## 5. Remaining Known Architectural Gaps (Tracked Backlog)

The config audit bugs from [docs/ARCHITECTURE.md §2](docs/ARCHITECTURE.md#2-current-state-audit--concrete-bugs-found) are fixed in `0.2.0` (see the status column there). Remaining items:

1. Live-only vs. installed-system files are not fully separated yet (Phase 1C; critical before any installer copies files to disk). The SDDM live credential hint is now config-gated (`showLiveHint=false` by default; enabled only by live-only `iso/airootfs/usr/share/sddm/themes/lithos/theme.conf.user`), but shared theme/skel/branding assets still live under `iso/airootfs/`.
2. `iso/airootfs/usr/local/bin/lithpkg` is still a verbatim mirror of `tools/lithpkg/lithpkg.py`; the `lithpkg` PKGBUILD now installs `/usr/bin/lithpkg` for the future `[lithos]` repo, but the ISO switch and deletion of the live mirror remain Phase 1C.
3. Stock `archinstall` installs plain Arch and does not carry over Lithos branding, themes, or `lithpkg` (Phase 2 Calamares installer pending; design contract in `docs/INSTALLER_DESIGN.md`, no Calamares modules implemented yet).
4. `packages/` now holds nine local PKGBUILDs (Batch 1A/1B plus Phase 1C prep `lithos-hooks` and the public `lithos-keyring`). `lithos-keyring` contains the release public key, pinned master ownertrust, empty revoked list, guarded install scriptlet, and unit tests; verifying secure offline backup of the secret key/revocation certificate remains maintainer-pending. `lithos-mirrorlist` has no active mirrors; production signing/hosting, `installer/calamares/`, and `configs/` are not yet implemented. `scripts/repo-build.sh` supports dependency-ordered `--dry-run` planning and local dependency `-I` injection into disposable clean-chroot copies; `scripts/repo-publish-check.sh` provides the publication preflight (real files/signatures/2 GiB limit) but no artifacts have been published. `iso/` is still the current ISO source of truth and does not consume `[lithos]`. Phase 1C checklists for the canonical-source flip, repo-aware clean-chroot builds, and `[lithos]` ISO wiring are in `docs/PHASE1C_CHECKLIST.md`.
5. Real clean-chroot builds of the local packages via `extra-x86_64-build` still need verification on a host with working sudo/devtools chroot access. Repo-aware dependency ordering, cycle/missing-dependency diagnostics, and `extra-x86_64-build -- -I ...` injection are implemented and covered offline by `scripts/repo-build.sh --dry-run` and `tests/unit/test_repo_build.py`; local `makepkg --nodeps` builds, `namcap`, conflict checks, and an ephemeral-key signing path were verified on the host. CI now runs `scripts/package-smoke.sh` (unprivileged `--local` build of all packages, throwaway GPG key generated inside a temporary `GNUPGHOME`, `cp -L` staging, and pinned `repo-publish-check.sh`; key/artifacts discarded), but this does not replace real clean-chroot verification.
6. `out.old/lithos-1.0.0-x86_64.iso` remains untouched pending explicit user confirmation before deletion.

---

## 6. Definition of Done (Every PR / AI Task)

Before concluding any change:
- [ ] `make check` and `make test-unit` pass, CI `shellcheck` passes for scripts, and `namcap`/`makepkg --printsrcinfo` pass as applicable.
- [ ] If packages changed: `make check-packages` passes or package availability is explicitly noted as unverified (with reason).
- [ ] If boot/SDDM/Plymouth/installer/desktop changed: QEMU BIOS + UEFI test plan executed or explicitly listed as pending user verification.
- [ ] Docs and roadmap checklists updated honestly (no aspirational `[x]`).
- [ ] `git diff` reviewed: no accidental secrets, leftover temp files, or unintended edits to unrelated files.
- [ ] Report clearly states: what changed, what was verified, what was NOT verified, and any follow-up risks.
