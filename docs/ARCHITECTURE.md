# Lithos Architecture

This document covers:
1. **How Lithos works today** (verified from the repository)
2. **Concrete audit findings & bugs** to fix immediately
3. **Target EndeavourOS/CachyOS-grade architecture** (subsystems & data flow)
4. **Target monorepo directory structure & safe migration plan**

---

## 1. Current Architecture (Alpha Live ISO)

```mermaid
flowchart LR
    A["iso/packages.x86_64(.minimal)"] --> B["mkarchiso (non-root userns)"]
    C["iso/pacman.conf"] --> B
    D["iso/airootfs/ + iso/grub/ + iso/syslinux/"] --> B
    E["iso/profiledef.sh"] --> B
    B --> F["pacstrap + customize_airootfs.sh"]
    F --> G["mkinitcpio (plymouth + kms + archiso)"]
    G --> H["airootfs.sfs (zstd -19)"]
    H --> I["Hybrid ISO (BIOS Syslinux + UEFI GRUB)"]
```

- **Build entry point**: `Makefile` delegates to `scripts/build-iso.sh`, which creates a disposable public-only build keyring (`scripts/prepare-build-keyring.sh`) and wraps `mkarchiso -C <generated-conf> -v -w $(WORK_DIR) -o $(OUT_DIR) $(PROFILE_DIR)` (`PROFILE_DIR` defaults to `iso`)
- **Current Alpha version**: `0.2.0` (SemVer during Alpha; see ADR-0012)
- **Variants**: `VARIANT=minimal` (default, 88 direct packages) and `VARIANT=full` (195 direct packages), both including all nine `[lithos]` packages
- **Boot**: BIOS via Syslinux (`iso/syslinux/syslinux.cfg`), UEFI via GRUB (`iso/grub/grub.cfg` + `iso/grub/loopback.cfg`)
- **Live desktop**: SDDM (X11 greeter, custom Qt6 theme) → KDE Plasma 6 (Wayland session)
- **Installer today**: `lithos-install` still launches stock `archinstall` (installs vanilla Arch; does **not** carry over Lithos branding, themes, `lithpkg`, or skel). Phase 2A adds the offline-tested installer foundation under `installer/calamares/` (selected-username validation/reservation, mode/layout/firewall policy, fail-closed cleanup, verifier, and Calamares job wrappers); it is not packaged or wired into the live ISO yet. The only `iso/` edit is adding `firewalld` to `iso/packages.x86_64.minimal`; no ISO has been rebuilt since.
- **Package manager wrapper**: `tools/lithpkg/lithpkg.py`, installed as `/usr/bin/lithpkg` by the `lithpkg` `[lithos]` package (package-local symlink; no live `/usr/local/bin/lithpkg` copy)

### ISO package sources

- **Arch repositories + signed `[lithos]`**: `iso/pacman.conf` enables `core`,
  `extra`, `multilib`, and `[lithos]` with `SigLevel = Required DatabaseOptional`
  and an explicit HTTPS GitHub Releases `repo-x86_64` server.
- **Disposable build-only keyring**: `scripts/prepare-build-keyring.sh` creates a
  temporary `GPGDir`/config containing the Arch Linux public keyring and the
  public Lithos key from `packages/lithos-keyring/lithos.gpg` (with an ephemeral
  local pacman master key); `mkarchiso -C` uses it and `scripts/build-iso.sh`
  cleans it up. No production signing key is needed or stored.
- **Live-only overlay**: `iso/airootfs/` is restricted to 13 live-only files
  (live credentials/sudoers, live pacman config/mirrorlist/hook,
  `pacman-init.service` and tmpfs keyring mount, archiso mkinitcpio hook, live
  Plymouth/SDDM config and `theme.conf.user`, `customize_airootfs.sh`, and
  `lithos-install`). Installed-system assets are canonical package files under
  `packages/`.
- **Live keyring**: `pacman-init.service` initializes the live tmpfs keyring and
  runs `pacman-key --populate archlinux lithos`; `lithos-keyring` ships
  `/usr/share/pacman/keyrings/lithos.gpg`. Installed systems do not use the
  tmpfs keyring units. The signed `repo-x86_64` release was refreshed on
  2026-12-29 with the six `0.2.0-2` packages and three unchanged baseline
  packages; both the minimal and full serial ISOs passed the 22-check QEMU
  BIOS/UEFI smoke tests, while offline key-custody verification, full
  Plasma-login/manual visual checks, and the archive-level `namcap` follow-up
  remain pending.

---

## 2. Current-State Audit — Concrete Bugs Found

These issues were identified directly by inspecting the current repository files:

| # | Severity | File | Finding | Fix (Phase 0) | Status |
|---|----------|------|---------|---------------|--------|
| 1 | **High** | `iso/airootfs/usr/share/lithos/config/pacman.conf` | Sets `LocalFileSigLevel = Optional TrustAll`, hardcodes `Architecture = x86_64`, enables `CheckSpace` (breaks in chroots), drifts completely from `iso/pacman.conf`. | Align with `iso/pacman.conf`; remove `TrustAll` (`LocalFileSigLevel = Optional`); use `Architecture = auto`. | **Fixed** (0.2.0) |
| 2 | **High** | `iso/airootfs/etc/sudoers.d/lithos` & `iso/airootfs/root/customize_airootfs.sh` | No architectural boundary between **live-only** settings (`NOPASSWD: ALL`, `lithos:lithos`, `root:lithos`, `pacman-init`, `archiso` hooks) and **installed-system** assets. | Separate `live-only` overlays from shared `packages/` PKGBUILDs before building any installer that copies files. | **Fixed in-tree** (Phase 1C): canonical assets moved into `packages/`; `iso/airootfs/` reduced to the 13-file live-only allowlist; `make check` enforces symlink isolation and `[lithos]` wiring |
| 3 | **Medium** | `iso/airootfs/usr/share/lithos/skel/.bashrc` | Hardcodes `lithos@\h` in `PS1`; globally exports `QT_QPA_PLATFORM=wayland`, `GDK_BACKEND=wayland`, `XDG_CURRENT_DESKTOP=KDE`, `XDG_SESSION_TYPE=wayland` (breaks X11 apps, SSH, other DEs); `sysinfo()` calls `lspci` though `pciutils` is missing from `iso/packages.x86_64.minimal`; `extract()` calls `unrar`/`7z` absent from minimal. | Use `\u@\h`; remove desktop env exports from `.bashrc`; guard optional commands or install `pciutils`; remove surprise `rm -i`/`cp -i` aliases if unwanted. | **Fixed** (0.2.0) |
| 4 | **Medium** | `iso/airootfs/usr/share/lithos/skel/.config/micro/settings.json` | Contains INI-style text (`[general]`, `autosave true`), **not valid JSON** — `micro` fails to parse it. | Rewrite as valid JSON matching `micro` schema. | **Fixed** (0.2.0): flat valid JSON plus bundled `lithos-riven-crest` colorscheme; verified against `micro` 2.0.15 |
| 5 | **Medium** | `iso/airootfs/usr/share/lithos/skel/.config/Kvantum/kvantum.kvconfig` | References `theme=Daemon2`, which is neither packaged nor shipped in `iso/airootfs/`. | Either ship the actual Kvantum theme or remove/default cleanly to Breeze. | **Fixed** (0.2.0): unused stub removed |
| 6 | **Medium** | `iso/airootfs/usr/share/lithos/skel/.config/nvim/init.lua` | Maps `<leader>` alone (`map("n", "<leader>", ":nohlsearch<CR>")`), interfering with `<leader>w`, `<leader>q`, `<leader>ff`, etc. Telescope mappings reference an uninstalled plugin. | Rebind search clear to `<leader>h` or `<Esc>`; guard or drop unused Telescope mappings. | **Fixed** (0.2.0) |
| 7 | **Low** | `iso/airootfs/usr/share/plasma/look-and-feel/org.lithos.desktop/contents/defaults` | Uses `Theme=breeze-dark` icons while `iso/packages.x86_64.minimal` explicitly installs `papirus-icon-theme`; uses `org.kde.breeze.desktop` KSplash. | Align icon theme choice and document default Plasma look-and-feel cleanly. | **Fixed** (0.2.0): `Papirus-Dark` aligned in LNF and `kdeglobals`; Breeze KSplash kept until a custom splash asset exists |
| 8 | **Low** | `tools/lithpkg/lithpkg.py` & `iso/airootfs/usr/local/bin/lithpkg` | Verbatim duplicate kept in sync manually (`cmp` in `Makefile`). | Package `lithpkg` via `packages/lithpkg/PKGBUILD` in Phase 1; delete duplicate copy. | **Fixed** (Phase 1C): live mirror deleted; `packages/lithpkg/lithpkg.py` is a relative symlink to the canonical source and both ISO variants install `/usr/bin/lithpkg` from `[lithos]`; minimal and full ISO QEMU BIOS/UEFI provenance checks passed 2026-12-29 |
| 9 | **Low** | `iso/packages.x86_64.minimal` | Header comment says `~120 packages` (README says 78 direct packages); installs `breeze-plymouth` even though custom `lithos` Plymouth theme is active; `iso/packages.x86_64` installs `apparmor` & `firewalld` without enabling/configuring them. | Reconcile comments and remove unused packages after testing. | **Partially fixed** (0.2.0 + Phase 2A): comments reconciled, `pciutils` added, unused `breeze-plymouth` removed from minimal; `firewalld` default for installed systems confirmed in ADR-0011, and Phase 2A adds tested firewalld zone XML/enablement/verification in `installer/calamares/`; `firewalld` is now listed in `iso/packages.x86_64.minimal`, but no ISO has been rebuilt with it and live package/ISO wiring remains Phase 2B |
| 10 | **Low** | `out.old/lithos-1.0.0-x86_64.iso` | 3.7 GiB stale root/subuid-owned artifact sitting in working tree (gitignored, wastes disk). | Remove manually after confirming with user. | **Deferred** (explicit user confirmation required) |
| 11 | **Process** | Repo root | No `tests/` (unit or automated QEMU smoke tests), no CI, no package repo, no AI rules (addressed by this doc PR). | Add `tests/`, `scripts/qemu-smoke.sh`, and keep `.github/workflows/ci.yml` passing. | **Partially fixed** (0.2.0 + Batch 1A/1B + Phase 1C + Phase 2A): CI JSON/TOML/YAML validation, shellcheck, ruff lint/format (including `installer/`), offline `lithpkg`/package-hook/keyring/repo/installer unit tests, QEMU smoke script with live `[lithos]` checks, nine published canonical PKGBUILDs plus two pre-publication Calamares package sources + `scripts/repo-build.sh` + `scripts/repo-publish-check.sh` + `scripts/package-smoke.sh` + `scripts/build-iso.sh`/`scripts/prepare-build-keyring.sh` + Phase 2A installer core/wrappers added; GitHub Releases `repo-x86_64` refreshed on 2026-12-29 with 22 assets (six `0.2.0-2` packages + three unchanged baseline packages + metadata/signatures) and minimal/full serial ISOs passed the 22-check QEMU BIOS/UEFI smoke tests including no failed systemd units and live `pacman -Syu`. Remaining: full Plasma login and manual visual checks, offline key custody, archive namcap follow-up, and Phase 2B-2 Calamares clean-chroot publication/ISO wiring/QEMU install tests |

---

## 3. Target System Architecture (EndeavourOS / CachyOS Grade)

The single biggest architectural difference between a "hobby archiso respin" and a **real distro** is:

> **The ISO does NOT define the distro. The signed `[lithos]` package repository + installer define the distro. The ISO is just one consumer of `[lithos]`.**

```mermaid
flowchart TD
    subgraph Repo["1. Package Pipeline (packages/)"]
        P1["PKGBUILDs (branding, themes, lithpkg, keyring, settings, kernel)"]
        P2["Clean Chroot Build (pkgctl/devtools) + namcap"]
        P3["GPG Sign + repo-add -s"]
        P4["HTTPS [lithos] Repo + Mirrors"]
        P1 --> P2 --> P3 --> P4
    end

    subgraph ISO["2. ISO Pipeline (iso/)"]
        I1["archiso profile (minimal/flagship/flavours)"]
        I2["Live-only overlay (live user, NOPASSWD, archiso hooks)"]
        I3["Calamares + Offline SquashFS"]
        I4["Signed Hybrid ISO + SHA256 + pkglist"]
        P4 --> I1
        I2 --> I1
        I1 --> I3 --> I4
    end

    subgraph Install["3. Installed System (Target Disk)"]
        T1["systemd-boot (UEFI) or GRUB (BIOS/Btrfs)"]
        T2["Btrfs subvolumes + Snapper + snap-pac"]
        T3["Optional LUKS2 + zram-generator"]
        T4["lithos-hwdetect (GPU/CPU/VM drivers)"]
        T5["Plasma 6 Wayland + Welcome/Doctor + lithpkg"]
        I4 --> T1
        T1 --> T2 --> T3 --> T4 --> T5
        P4 -->|"Ongoing pacman -Syu"| T5
    end
```

### Key Subsystems

| Subsystem | Design | Why |
|-----------|--------|-----|
| **Repository (`[lithos]`)** | Signed pacman repo built cleanly from `packages/*/PKGBUILD` with offline GPG key | Installed systems receive branding, security, theme, kernel, and tool updates via `pacman -Syu` — identical to EndeavourOS/CachyOS |
| **Installer (`installer/`)** | **Calamares** (offline + online netinstall modes) + optional `lithos-install --cli` (`archinstall` wrapper with Lithos JSON profile). Phase 2A foundation in-tree under `installer/calamares/` (selected-username validation/reservation, Offline/Online policy, Btrfs/ext4/LUKS2 layout rendering, firewalld, opt-in paru, fail-closed cleanup/verifier, job wrappers, `users.conf`/`removeuser.conf`, offline tests); Calamares packaging and live wiring pending | Best-in-class Arch installer UX, extensible Python/shell modules, clean separation of live-only artifacts |
| **Filesystem & Recovery** | Btrfs default (`@`, `@home`, `@log`, `@pkg`, `@snapshots`, `zstd:3`) + `snapper` + `snap-pac` + bootable snapshots | Rolling-release safety net: broken update? Reboot into previous snapshot in 5 seconds |
| **Bootloader** | `systemd-boot` (default UEFI, simple & fast) + `GRUB` (BIOS + optional UEFI Btrfs snapshot menu) | Matches EndeavourOS modern default while supporting legacy BIOS & snapshot boot |
| **Hardware Detection** | `lithos-hwdetect` (detects CPU ucode, Intel/AMD/NVIDIA/hybrid GPUs, VMs, Wi-Fi quirks) | "Just works" out of the box across laptops, desktops, and VMs |
| **Kernel Strategy** | Arch `linux` + optional `linux-lts` fallback; optional benchmarked `linux-lithos` (BORE/EEVDF, `sched-ext`) later in Phase 4 | Reliability first; performance differentiation backed by published numbers |
| **User Tools** | `lithpkg` (pacman + Flatpak + optional AUR adapter), `lithos-welcome`, `lithos-doctor`, `lithos-bugreport` (redacted logs) | Smooth onboarding & self-service diagnostics without bloat |
| **Testing & Release** | Unit tests (`pytest`) + `shellcheck` + `qmllint` + `namcap` + automated QEMU BIOS/UEFI serial smoke tests + signed release manifest | Prevents silent regressions across Arch rolling updates |

### Live-Only vs. Installed Separation Rule

| Component | Live ISO | Installed System |
|-----------|----------|------------------|
| `lithos-branding`, `lithos-skel`, `lithos-desktop-kde` | Yes (from `[lithos]`) | Yes (from `[lithos]`) |
| `lithpkg`, `lithos-doctor`, `lithos-welcome` | Yes (from `[lithos]`) | Yes (from `[lithos]`) |
| `lithos-keyring`, `lithos-mirrorlist`, `lithos-hooks` | Yes (from `[lithos]`) | Yes (from `[lithos]`) |
| `lithos-sddm-theme` | Yes (+ live-only `theme.conf.user` enabling `showLiveHint=true`) | Yes (**no** `theme.conf.user`; package default `showLiveHint=false`) |
| `/etc/sudoers.d/lithos-live` (`NOPASSWD: ALL`) | **Live-only** | **NEVER** |
| Default user `lithos:lithos` & `root:lithos` | **Live-only** | **NEVER** (created by installer) |
| `pacman-init.service` & `etc-pacman.d-gnupg.mount` | **Live-only** | **NEVER** (real keyring on disk) |
| `archiso` / `archiso_loop_mnt` mkinitcpio hooks | **Live-only** | **NEVER** (rebuilt for target disk) |

---

## 4. Target Monorepo Structure & Migration Plan

### Target Directory Layout

**Phase 0 status**: The archiso profile now lives under `iso/` and host setup
lives at `scripts/setup-host.sh` (the root `setup.sh` remains a thin wrapper).

**Phase 1C cutover status**: `packages/` contains nine published canonical
PKGBUILDs: `lithpkg`, `lithos-branding`, `lithos-skel`, `lithos-sddm-theme`,
`lithos-plymouth-theme`, `lithos-desktop-kde`, `lithos-hooks`,
`lithos-mirrorlist` (active HTTPS GitHub Releases `repo-x86_64` mirror,
`0.2.0-2`), and `lithos-keyring` (public key export, master-fingerprint
ownertrust, empty revoked list, and guarded `pacman-key --populate lithos`
install scriptlet). Phase 2B-1 adds two pre-publication package directories,
`lithos-calamares` and `lithos-calamares-config`, which are not yet in ISO
package lists. Shared installed-system assets were flipped into `packages/`
as regular files; the reviewed package symlinks are
`packages/lithpkg/lithpkg.py -> ../../tools/lithpkg/lithpkg.py` and the
top-level `packages/lithos-calamares-config/` canonical-source links into
`installer/calamares/`. `iso/airootfs/` holds only the documented live-only
allowlist. `lithos-hooks`
supplies only first-party hooks not owned upstream: guarded priority-80 Plymouth
theme selection on install/upgrade of `lithos-plymouth-theme` (the theme package
ships a trigger-only `/usr/lib/initcpio/install/lithos-plymouth-theme` file so
upstream `90-mkinitcpio-install.hook` rebuilds once) and guarded systemd-boot ESP
refresh on `systemd` upgrades; upstream mkinitcpio/snap-pac/GRUB hooks remain
package-owned. `scripts/repo-build.sh` topologically orders packages from
`makepkg --printsrcinfo` dependencies, supports `--dry-run`/`--print-plan`, and
builds all packages into an unsigned local repo for development while injecting
local dependency archives into disposable clean-chroot copies via
`extra-x86_64-build -- -I ...`; optional signing uses an external
`LITHOS_GPG_KEY`. `scripts/repo-publish-check.sh` is the publication preflight
for dereferenced flat files/signatures, requiring a pinned signer fingerprint,
bidirectional `lithos.db` <-> archive consistency, rejects raw `.tar.*`
duplicates, and enforces `< 2 GiB` assets. The maintainer refreshed the signed
GitHub Releases `repo-x86_64` repository on 2026-12-29: exactly 22 assets, with
the six `0.2.0-2` packages plus the three unchanged baseline packages, validated
against pinned master fingerprint `A47983A166F45DCE40B4F1023275A3B627D50F47`;
obsolete `0.2.0-1` assets were removed. `iso/pacman.conf` and
the live `/usr/share/lithos/config/pacman.conf` enable `[lithos]` with
`SigLevel = Required DatabaseOptional`; both ISO variants install all nine
packages; `scripts/prepare-build-keyring.sh` + `scripts/build-iso.sh` build with
a disposable public-only keyring (Arch + Lithos public keys and an ephemeral local
pacman master key). The SDDM package defaults `showLiveHint=false`; only the
live-only `iso/airootfs/usr/share/sddm/themes/lithos/theme.conf.user` enables the
live credential hint. Both the minimal and full serial ISOs passed the
22-check QEMU BIOS/UEFI smoke tests (including no failed systemd units and
live `pacman -Syu` syncing the signed `[lithos]` repository), with Riven Crest
SDDM and live-hint screendumps inspected for both variants. Still pending:
full Plasma user-session login and manual GRUB/Plymouth visual checks, offline
secret-key/revocation custody verification, archive-level `namcap` follow-up
(`lithos-branding` missing `hicolor-icon-theme` dependency — dependency added
in-tree as `pkgrel=3`, pending clean-chroot rebuild/signing/republish), external
ISO hosting plan, and `configs/` shared templates. Phase 2A implements the
installer foundation under `installer/calamares/` (core modules,
selected-username validation/reservation, Calamares job wrappers,
`settings.conf`, `users.conf`/`removeuser.conf`, branding, standalone CLIs,
and offline pytest coverage); Calamares packaging
(`docs/CALAMARES_PACKAGING.md`), live ISO
wiring, partition/Online execution, and QEMU install tests remain Phase 2B
(the Phase 2 design contract is in [INSTALLER_DESIGN.md](INSTALLER_DESIGN.md)).
Actionable evidence checklist in [PHASE1C_CHECKLIST.md](PHASE1C_CHECKLIST.md).

```text
lithos/
├── AGENTS.md                       # Canonical AI & contributor rules (single source of truth)
├── CLAUDE.md                       # Pointer to AGENTS.md
├── CONTRIBUTING.md                 # Contribution workflow & PR checklist
├── SECURITY.md                     # Security posture, key policy, vulnerability reporting
├── LICENSE                         # GPL-3.0-only
├── Makefile                        # Unified top-level orchestrator
├── README.md                       # Public overview & quick start
├── .github/
│   ├── workflows/ci.yml            # Static checks, tests, future package/ISO CI
│   └── ISSUE_TEMPLATE/             # Bug report & feature request templates (Phase 6)
│
├── iso/                            # Archiso profile (moved from repo root in Phase 0)
│   ├── profiledef.sh
│   ├── pacman.conf                 # Build-time pacman.conf (official + [lithos] repo)
│   ├── packages.x86_64.minimal     # Minimal live variant
│   ├── packages.x86_64             # Flagship Plasma 6 variant
│   ├── grub/                       # UEFI GRUB configs & theme
│   ├── syslinux/                   # BIOS Syslinux configs & splash
│   └── airootfs/                   # STRICTLY live-only overlays (shrinks as packages/ grows!)
│
├── packages/                       # PKGBUILDs for the signed [lithos] repo (Phase 1+)
│   ├── lithos-keyring/
│   ├── lithos-mirrorlist/
│   ├── lithos-branding/
│   ├── lithos-sddm-theme/
│   ├── lithos-plymouth-theme/
│   ├── lithos-desktop-kde/
│   ├── lithos-skel/
│   ├── lithos-hooks/
│   ├── lithos-settings/            # Measured sysctl / udev / zram defaults (Phase 3/4)
│   ├── lithpkg/
│   ├── lithos-welcome/
│   ├── lithos-doctor/
│   ├── lithos-calamares-config/
│   └── linux-lithos/               # Optional custom kernel (Phase 4)
│
├── installer/                      # Installer configs & custom modules (Phase 2+)
│   ├── calamares/
│   │   ├── settings.conf
│   │   ├── branding/lithos/
│   │   ├── lithos_postinstall.py   # standalone cleanup/config/verify CLI
│   │   ├── lithos_verify.py        # standalone target verifier CLI
│   │   └── modules/
│   │       ├── users.conf          # reserved `lithos`, wheel sudo, no autologin
│   │       ├── removeuser.conf     # remove live `lithos` account before users
│   │       ├── lithos_installer/   # pure accounts/modes/layout/firewall/cleanup/verify core
│   │       ├── lithos_postinstall/ # Calamares Python job wrapper
│   │       └── lithos_verify/      # Calamares Python job wrapper
│   └── archinstall/                # Optional CLI/headless JSON profile (planned)
│
├── tools/                          # Source code for first-party tools
│   ├── lithpkg/                    # Canonical Python (or later Rust) source
│   ├── lithos-welcome/
│   ├── lithos-doctor/
│   └── lithos-hwdetect/
│
├── configs/                        # Shared non-live templates (single source for PKGBUILDs)
│   ├── pacman/
│   ├── skel/
│   ├── security/
│   └── desktop/
│
├── scripts/                        # Build, repo, signing, USB, and QA automation
│   ├── setup-host.sh               # Moved from ./setup.sh (keep root wrapper if helpful)
│   ├── repo-build.sh               # Clean chroot PKGBUILD builder + GPG sign + repo-add
│   ├── make-live-usb.sh            # Safe USB writer with optional persistence partition
│   ├── qemu-smoke.sh               # Automated headless BIOS/UEFI serial smoke test
│   └── release.sh                  # Checksum, GPG sign, pkglist manifest, tag notes
│
├── tests/                          # Automated tests
│   ├── unit/                       # pytest for lithpkg, lithos-doctor, installer helpers
│   ├── integration/                # chroot / pacman config / PKGBUILD validation
│   └── qemu/                       # Smoke-test assertions & fixtures
│
└── docs/                           # Complete project documentation
    ├── README.md                   # Master index
    ├── ROADMAP.md
    ├── ARCHITECTURE.md
    ├── DECISIONS.md
    ├── STANDARDS.md
    ├── AI_GUIDE.md
    ├── RUST_OS_BRIDGE.md
    ├── PHASE1C_CHECKLIST.md
    ├── INSTALLER_DESIGN.md
    ├── CALAMARES_PACKAGING.md
    ├── building.md
    ├── live-environment.md
    └── testing.md
```

### Migration Procedure (Phase 0 — applied)

> **Never move profile files while an `mkarchiso` build is running.**

1. **Wait for any active rebuild to complete** and verify the built ISO(s) in QEMU.
2. **Branch**: `git checkout -b chore/monorepo-layout`.
3. **Move archiso profile with `git mv`** (preserves full git history):
   - `profiledef.sh`, `pacman.conf`, `packages.x86_64*`, `airootfs/`, `grub/`, `syslinux/` → `iso/`
   - `setup.sh` → `scripts/setup-host.sh`, with a thin root `./setup.sh` wrapper calling `scripts/setup-host.sh`
4. **Update paths in**:
   - `Makefile` (`PROFILE_DIR ?= iso`, `mkarchiso ... "$(PROFILE_DIR)"`)
   - `.github/workflows/ci.yml`
   - `docs/building.md`, `docs/testing.md`, `docs/live-environment.md`, `AGENTS.md`, `README.md`
5. **Verify and merge**:
   - `make check` passes
   - `make build VARIANT=minimal` builds cleanly from `iso/`
   - `scripts/qemu-smoke.sh bios <iso>` and `scripts/qemu-smoke.sh efi <iso>` pass
   - Merge to `master` before starting Phase 1 PKGBUILDs.
