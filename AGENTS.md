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
| Current stage | **Phase 0 / Alpha live ISO** — BIOS/UEFI boot, SDDM + Plasma 6 Wayland, `lithpkg`, stock `archinstall` launcher |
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
| AI workflow, prompt patterns, verification matrix | [docs/AI_GUIDE.md](docs/AI_GUIDE.md) |
| Future from-scratch Rust OS roadmap (separate project) | [docs/RUST_OS_BRIDGE.md](docs/RUST_OS_BRIDGE.md) |
| Current build/live/test instructions | [docs/building.md](docs/building.md), [docs/live-environment.md](docs/live-environment.md), [docs/testing.md](docs/testing.md) |
| Security policy & key handling | [SECURITY.md](SECURITY.md) |
| Contributor workflow | [CONTRIBUTING.md](CONTRIBUTING.md) |

---

## 2. Current Reality vs. Target State

**Always check the live repository before assuming target directories exist.**

- **Current layout (root-level archiso profile)**: `profiledef.sh`, `pacman.conf`, `packages.x86_64.minimal`, `packages.x86_64`, `airootfs/`, `grub/`, `syslinux/`, `tools/lithpkg/lithpkg.py`, `Makefile`, `setup.sh`, `docs/`.
- **Target layout (Phase 0 migration — after active ISO build is finished & committed)**: `iso/` (archiso profile), `packages/` (PKGBUILDs for `[lithos]` repo), `installer/` (Calamares config & modules), `tools/` (`lithpkg`, `lithos-welcome`, `lithos-assistant`, `lithos-doctor`), `configs/` (shared base config templates), `scripts/` (build, repo, sign, smoke-test helpers), `tests/` (unit, integration, QEMU smoke), `docs/`.
- See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#4-target-monorepo-structure--migration-plan) for the exact migration procedure.

### Active Uncommitted / In-Flight Build Guardrail

Before running `make build`, `make clean`, or moving profile files:
1. Check `git status` and check whether `/var/tmp/lithos-work` is actively being written to.
2. **Never** move, delete, or overwrite `out/`, `/var/tmp/lithos-work`, or profile files while an `mkarchiso` / `mksquashfs` build is running.
3. Never delete `out.old/` without explicit user confirmation (it may hold root/subuid-owned reference ISOs).

---

## 3. Non-Negotiable Engineering Rules

### 3.1 Honesty & Verification
1. **Never fabricate features, package names, repo URLs, flags, or test results.**
   - Verify Arch package names against configured repos (`pacman --config pacman.conf -Si <pkg>` or `make check-packages`).
   - Do not claim an ISO boots on physical hardware, supports Secure Boot, persists changes, or installs Lithos branding until you actually implement and verify it.
2. **If a format or capability is unsupported, fail explicitly with a helpful message** (as `lithpkg` does for `.deb`, `.rpm`, `.lpk`, `.snap`).
3. **Update docs in the same change** whenever behavior, credentials, commands, packages, or directory layout changes.

### 3.2 PKGBUILD-First & Single Source of Truth
1. **No new sprawling blobs in `airootfs/` for features that belong on the installed system.**
   - Target rule (enforced starting Phase 1): branding, themes, skel dotfiles, `lithpkg`, hooks, mirrorlists, keyring, welcome app, and installer configs live in `packages/` as proper Arch `PKGBUILD`s and are installed into **both** the live ISO and target disk via `[lithos]` pacman repo.
2. **Live-only files must stay strictly live-only** and MUST never leak onto installed systems:
   - Passwordless sudo (`/etc/sudoers.d/lithos`: `%wheel ALL=(ALL:ALL) NOPASSWD: ALL`)
   - Default live user (`lithos` / `lithos`) and live root password (`root` / `lithos`)
   - `pacman-init.service` and `etc-pacman.d-gnupg.mount` (tmpfs keyring)
   - `mkinitcpio` `archiso` / `archiso_loop_mnt` hooks
   - SDDM live-credential hint banner
3. **No unverified file duplication**: while `tools/lithpkg/lithpkg.py` is mirrored at `airootfs/usr/local/bin/lithpkg`, always edit `tools/lithpkg/lithpkg.py` and keep them byte-identical (`make check` verifies with `cmp`) until `lithpkg` moves to a `PKGBUILD`.

### 3.3 Security & Credentials
1. **Never commit private GPG keys, Secure Boot private keys, signing tokens, SSH keys, API keys, or user passwords** (the only allowed plaintext password in git is the documented live ISO credential `lithos` / `lithos`).
2. **Never weaken pacman signature verification** in production configs.
   - `SigLevel = Required DatabaseOptional` is mandatory for remote repos.
   - Avoid `TrustAll` for `LocalFileSigLevel` on installed systems (known bug in current live `pacman.conf`; fix to `Optional` in Phase 0).
3. **Never add `--overwrite '*'` by default**, disable TLS verification (`curl -k`, HTTP mirrors), or run unreviewed remote `curl | sh` scripts.
4. **Never add `NOPASSWD: ALL` to installed systems.** Installed users get standard `%wheel ALL=(ALL:ALL) ALL`.
5. **No arbitrary AUR execution during ISO build.** Official Arch repos + signed `[lithos]` repo only for ISO builds. AUR access on installed systems is opt-in (via documented helper or `makepkg`).

### 3.4 Shell, Python, QML & Config Quality
- **Bash**: `#!/usr/bin/env bash`, `set -euo pipefail`, quote all variable expansions (`"$var"`), pass `bash -n` and `shellcheck` (when installed).
- **Python**: Python 3.11+ style, type annotations, stdlib-first for core tools (`lithpkg`, build scripts), no bare `except:`, unit tests for pure logic.
- **QML / SDDM**: Qt6-compatible QML (`Theme-API=2.0`, `QtVersion=6`), must pass `qmllint`. Never hardcode broken font/asset paths.
- **JSON / TOML / INI**: Validate syntax! (Example bug already found: `.config/micro/settings.json` currently contains INI syntax instead of JSON.)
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
# 1. Install build & test dependencies on Arch host (does not modify host lithpkg/Flatpak)
./setup.sh

# 2. Static validation (shell, Python, lithpkg mirror, GRUB, QML, duplicate packages)
make check

# 3. Verify every package exists in official Arch repos (needs synced host pacman db)
make check-packages

# 4. Build ISO (non-root; default VARIANT=minimal)
make build VARIANT=minimal
make build VARIANT=full

# 5. Inspect built ISO & checksum
make iso-info

# 6. Boot tests in QEMU
make test-bios
make test-efi
```

> Never run `make build` as `root` unless debugging a specific chroot issue; normal builds run unprivileged via `unshare`.

---

## 5. Known Concrete Bugs in Current Code (Tracked Backlog)

See full details and file links in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#2-current-state-audit--concrete-bugs-found):

1. `airootfs/usr/share/lithos/config/pacman.conf` uses `LocalFileSigLevel = Optional TrustAll`, `Architecture = x86_64`, and `CheckSpace` (drifts from root `pacman.conf`).
2. `airootfs/usr/share/lithos/skel/.bashrc` hardcodes `lithos@\h` in `PS1`, exports Wayland/KDE vars globally, and calls `lspci` (`pciutils` missing from minimal list).
3. `airootfs/usr/share/lithos/skel/.config/micro/settings.json` is not valid JSON.
4. `airootfs/usr/share/lithos/skel/.config/Kvantum/kvantum.kvconfig` references missing `theme=Daemon2`.
5. `airootfs/usr/share/lithos/skel/.config/nvim/init.lua` maps `<leader>` alone to `:nohlsearch<CR>`, conflicting with `<leader>w`, `<leader>q`, `<leader>ff`, etc.
6. `airootfs/usr/share/plasma/look-and-feel/org.lithos.desktop/contents/defaults` sets `breeze-dark` icons while minimal ships `papirus-icon-theme`, and uses `org.kde.breeze.desktop` splash.
7. `airootfs/usr/local/bin/lithpkg` is a verbatim duplicate of `tools/lithpkg/lithpkg.py` instead of a package.
8. Live-only vs installed-system files are not separated yet (critical before any installer copies files to disk).
9. Zero unit tests, zero automated QEMU smoke tests, and stock `archinstall` installs plain Arch.

---

## 6. Definition of Done (Every PR / AI Task)

Before concluding any change:
- [ ] `make check` passes (and `shellcheck`, `pytest`, `namcap`, `makepkg --printsrcinfo` as applicable once added).
- [ ] If packages changed: `make check-packages` passes or package availability is explicitly noted as unverified (with reason).
- [ ] If boot/SDDM/Plymouth/installer/desktop changed: QEMU BIOS + UEFI test plan executed or explicitly listed as pending user verification.
- [ ] Docs and roadmap checklists updated honestly (no aspirational `[x]`).
- [ ] `git diff` reviewed: no accidental secrets, leftover temp files, or unintended edits to unrelated files.
- [ ] Report clearly states: what changed, what was verified, what was NOT verified, and any follow-up risks.
