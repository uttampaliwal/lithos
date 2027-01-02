# Lithos Master Roadmap

This roadmap takes Lithos from a **working Alpha live ISO** to a **serious, daily-driver EndeavourOS/CachyOS-grade Arch Linux distribution**, and then cleanly launches the **separate from-scratch Rust OS** project.

> **Guiding Principle**: Ship working, reproducible, honest milestones. Never jump to Phase N+1 until Phase N's **Exit Gate** passes.

---

## Executive Snapshot

| Track | Current Status | Target Definition of Success |
|-------|---------------|------------------------------|
| **Track A — Lithos Linux** (this repo) | Alpha live ISO (BIOS/UEFI, Plasma 6 Wayland, `lithpkg`, stock `archinstall`) | Installable, branded, snapshot-capable, signed-repo rolling distro with Calamares, hardware/GPU handling, Welcome/Assistant apps, automated CI & QEMU smoke tests, tested on real hardware |
| **Track B — Scratch Rust OS** (future **separate** repo) | Not started (intentionally deferred) | Bootable `x86_64` `no_std` Rust kernel in QEMU + real hardware with memory management, preemptive scheduling, syscalls, VFS, IPC, userspace shell, and basic graphics |

### Timeline Guidance (Solo / AI-Assisted Pace)

Treat phases as **capability gates**, not calendar promises. Approximate effort for a solo developer working with AI assistance:
- Phase 0 (Stabilize & Restructure): **1–2 weeks**
- Phase 1 (Custom Signed Repo & PKGBUILD-First): **2–4 weeks**
- Phase 2 (Real Installer — Calamares + Btrfs/LUKS2): **3–5 weeks**
- Phase 3 (Daily-Driver OS Experience — EndeavourOS Parity): **4–6 weeks**
- Phase 4 (Performance & Hardware Polish — CachyOS Parity): **4–8 weeks**
- Phase 5 (Security, Persistence & Secure Boot): **3–5 weeks**
- Phase 6 (CI/CD, Automation, Releases & Real Hardware QA): **3–4 weeks**
- Phase 7 (Multi-Flavour Ecosystem & Community Readiness): **ongoing**
- Track B (Scratch Rust OS, separate repo): **start after Phase 2 or Phase 3** (or whenever Track A reaches stable daily-driver usability)

---

## Phase 0 — Stabilize, Fix Audit Bugs & Professionalize Repo

**Goal**: Eliminate current config drift/bugs, establish AI rules & CI, and move to a clean monorepo layout **after** the current ISO rebuild finishes and uncommitted changes are committed.

### Deliverables
- [x] `AGENTS.md`, `CLAUDE.md`, `CONTRIBUTING.md`, `SECURITY.md`
- [x] Core planning docs (`ROADMAP.md`, `ARCHITECTURE.md`, `DECISIONS.md`, `STANDARDS.md`, `AI_GUIDE.md`, `RUST_OS_BRIDGE.md`)
- [x] Baseline GitHub Actions CI workflow (`.github/workflows/ci.yml`)
- [x] Finish verifying the in-flight minimal ISO build (with SDDM credential hint) and commit current `Main.qml`, `README.md`, `docs/live-environment.md` changes
- [ ] Clean up stale `out.old/` (confirm with user before deleting)
- [x] Fix Phase 0 config audit bugs from [ARCHITECTURE.md §2](ARCHITECTURE.md#2-current-state-audit--concrete-bugs-found):
  - Remove `TrustAll` from live `iso/airootfs/usr/share/lithos/config/pacman.conf`; align `Architecture = auto`; guard `CheckSpace`
  - Fix `.bashrc` (`\u@\h`, remove global Wayland/KDE exports, add `pciutils` or remove `lspci` dependency)
  - Fix `.config/micro/settings.json` (valid JSON matching micro 2.x options)
  - Fix `.config/Kvantum/kvantum.kvconfig` (valid installed theme or remove stub)
  - Fix `.config/nvim/init.lua` (`<leader>` mapping conflict)
  - Align icon theme (`papirus-icon-theme` vs `breeze-dark`) and Plasma look-and-feel defaults
  - Reconcile stale comments in `iso/packages.x86_64.minimal`
  - Remaining architectural items from §2 (live-only boundary, `lithpkg` packaging) are tracked under Phase 1
- [x] Move archiso profile under `iso/` and host setup under `scripts/setup-host.sh` (with root `setup.sh` wrapper); update `Makefile`, CI, and docs paths (verified with a fresh `0.2.0` minimal ISO in QEMU BIOS + UEFI)
- [x] Add `shellcheck` + `pytest` unit tests for `lithpkg` (parsing, validation, unsupported-format rejection, doctor logic via mocks)
- [x] Add automated headless QEMU serial smoke-test script (`scripts/qemu-smoke.sh`) verifying boot to login target + service health

### Exit Gate
- `make check`, `make check-packages`, `pytest`, and `shellcheck` all pass in CI
- Minimal ISO builds cleanly from the new `iso/` layout and boots in QEMU BIOS + UEFI
- Zero known config syntax bugs in shipped dotfiles

---

## Phase 1 — Custom Signed `[lithos]` Repository & PKGBUILD-First Architecture

**Goal**: Stop shipping installed-system files as loose `iso/airootfs/` blobs. Like EndeavourOS and CachyOS, make Lithos **real Arch packages** in a signed pacman repository.

> **Batch 1A/1B + Phase 1C cutover progress (9 canonical PKGBUILDs, signed
> `[lithos]` repo wired into the ISO):**
> `packages/lithpkg`, `lithos-branding`, `lithos-skel`, `lithos-sddm-theme`,
> `lithos-plymouth-theme`, `lithos-desktop-kde`, `lithos-hooks`,
> `lithos-mirrorlist` (active HTTPS GitHub Releases `repo-x86_64` mirror,
> `0.2.0-2`), and `lithos-keyring` now hold the canonical installed-system
> assets as regular files; the only remaining package symlink is
> `packages/lithpkg/lithpkg.py -> ../../tools/lithpkg/lithpkg.py`. The live-only
> `iso/airootfs/` overlay is reduced to 13 files, and `make check` enforces
> symlink isolation, both package-list coverage, `SigLevel` policy, and
> `[lithos]` wiring. `scripts/repo-build.sh` derives local dependency edges from
> `makepkg --printsrcinfo`, topologically orders `packages/*`, supports
> `--dry-run`/`--print-plan`, and injects local dependency archives into
> disposable clean-chroot copies with `extra-x86_64-build -- -I ...`; ordering,
> cycle/missing-dependency diagnostics, and `-I` argument construction are
> covered offline by `tests/unit/test_repo_build.py`. The maintainer completed
> the authoritative signed clean-chroot baseline build of all nine packages and
> the refreshed six-package `0.2.0-2` rebuild, regenerated signed
> `lithos.db`/`lithos.files`, passed `scripts/repo-publish-check.sh` for the
> 22-file flat staging set (9 archives + 9 `.sig` + 4 metadata/signature, pinned
> master fingerprint `A47983A166F45DCE40B4F1023275A3B627D50F47`), and published
> the refreshed release to the public GitHub Releases tag `repo-x86_64` on
> 2026-12-29 with the six `0.2.0-2` packages and three unchanged baseline
> packages (`lithos-hooks 0.2.0-1`, `lithos-keyring 0.2.0-1`, `lithpkg 1.0.0-1`);
> obsolete `0.2.0-1` assets were deleted only after remote metadata/signature
> verification. Minimal/full ISO cutover adds `[lithos]` to `iso/pacman.conf`
> (explicit HTTPS server) and live `/usr/share/lithos/config/pacman.conf`
> (`Include = /etc/pacman.d/lithos-mirrorlist`), lists all nine packages in both
> variants, and populates Arch + Lithos keys in `pacman-init.service`.
> `scripts/prepare-build-keyring.sh` + `scripts/build-iso.sh` build with a
> disposable public-only keyring passed via `mkarchiso -C` (no production
> private key required); `make build` delegates to it. `lithos-hooks` keeps only
> first-party hooks (guarded priority-80 Plymouth selection without `-R`,
> trigger-only mkinitcpio file in `lithos-plymouth-theme`, guarded systemd-boot
> ESP refresh); the SDDM package defaults `showLiveHint=false` with live-only
> `theme.conf.user`; `lithos-keyring` packages the real public key, pinned
> ownertrust, empty revoked list, and guarded populate scriptlet.
> Hardening/CI: `make check` enforces `ruff` when installed, package-list and
> symlink/policy checks, and `scripts/package-smoke.sh` builds/signs/stages all
> packages with a throwaway key and pinned `repo-publish-check.sh` preflight.
> Verification completed 2026-12-29: both the minimal and full serial ISOs
> built against the refreshed release installed all nine signed `[lithos]`
> packages (six at `0.2.0-2`) and passed the 22-check QEMU BIOS and UEFI smoke
> tests, including no failed systemd units and live `pacman -Syu` syncing the
> signed `[lithos]` repository (the minimal run also upgraded `fontconfig`);
> SDDM screendumps confirmed the Riven Crest theme and live-login hint for
> both variants. A negative `mkarchiso` run against an unsigned local repo copy
> failed as expected. Phase 1 is **not** complete yet: full Plasma login and
> manual GRUB/Plymouth visual checks, offline secret-key/revocation backup
> custody verification, the archive-level `namcap` follow-up
> (`lithos-branding` missing `hicolor-icon-theme` dependency), and an external
> ISO mirror/object-storage plan remain pending. Details and evidence are
> tracked in [PHASE1C_CHECKLIST.md](PHASE1C_CHECKLIST.md).

### Deliverables
- [ ] Create GPG release/package signing key pair (offline primary key + signing subkey; **never** committed to git) — certify-only primary key `A47983A166F45DCE40B4F1023275A3B627D50F47` and signing subkey `B844C3EE96D7A210443B48417F863EF91417BE21` exist and the public key is packaged in `lithos-keyring`; offline-generation/custody verification and secure backup confirmation remain pending. Ceremony documented in `packages/lithos-keyring/README.md`.
- [ ] Author initial `packages/` PKGBUILDs:
  - [x] `lithos-keyring` (public GPG key + trusted pacman-key setup) — PKGBUILD, `.SRCINFO`, public `lithos.gpg`, `lithos-trusted` master ownertrust, empty `lithos-revoked`, guarded install scriptlet, unit tests, local build/namcap, and disposable `pacman-key --populate lithos` test verified; offline backup remains tracked above
  - [x] `lithos-mirrorlist` (Lithos repo mirrors, HTTPS only) — active HTTPS GitHub Releases `repo-x86_64` mirror source committed (`0.2.0-2`, hash updated); signed clean-chroot rebuild/republish verified 2026-12-29 and obsolete `0.2.0-1` asset/signature removed
  - [x] `lithos-branding` (`/usr/lib/os-release`, logos, wallpapers, desktop branding) — Batch 1A; Riven Crest Variant E refresh (`0.2.0-2`) rebuilt/signed and published to `repo-x86_64` 2026-12-29
  - [x] `lithos-sddm-theme` (Qt6 SDDM theme — without live-only credential hint on installed systems!) — Batch 1B, live hint gated by live-only `theme.conf.user`; Riven Crest refresh (`0.2.0-2`) rebuilt/signed and published to `repo-x86_64` 2026-12-29
  - [x] `lithos-plymouth-theme` (Plymouth boot splash) — Batch 1B; Riven Crest refresh (`0.2.0-2`) rebuilt/signed and published to `repo-x86_64` 2026-12-29
  - [x] `lithos-desktop-kde` (meta-package + Plasma 6 Look-and-Feel + sane default configs) — Batch 1B; Riven Crest palette refresh (`0.2.0-2`) rebuilt/signed and published to `repo-x86_64` 2026-12-29
  - [x] `lithos-skel` (shared clean dotfiles installed to `/etc/skel`) — Batch 1A, deployed from `/usr/share/lithos/skel/`; Riven Crest theme rename (`0.2.0-2`) rebuilt/signed and published to `repo-x86_64` 2026-12-29
  - [x] `lithpkg` (canonical CLI package replacing the `iso/airootfs/usr/local/bin/lithpkg` mirror) — `packages/lithpkg/lithpkg.py` symlinks to `tools/lithpkg/lithpkg.py`; live mirror deleted; both ISO variants install `/usr/bin/lithpkg` from `[lithos]` (minimal and full QEMU verification passed 2026-12-29)
  - [x] `lithos-hooks` (minimal first-party pacman hooks: guarded Plymouth theme selection plus systemd-boot ESP refresh; upstream mkinitcpio/snap-pac/GRUB hooks stay package-owned) — local package with unit tests; baseline clean-chroot/publication verification completed
- [x] Implement `scripts/repo-build.sh` (clean chroot build with `pkgctl` / `devtools` `extra-x86_64-build`, `namcap` check, GPG sign, `repo-add -s -v`); local builds and ephemeral-key signing verified
- [ ] Verify clean-chroot builds with `extra-x86_64-build` (maintainer completed the baseline all-nine and refreshed six-package `0.2.0-2` signed clean-chroot builds and published the 22-asset release; repo-aware ordering and `-I` dependency injection are implemented and offline-tested; a standalone single-package `lithos-desktop-kde` invocation is not separately recorded, and archive-level namcap follow-up is tracked in the checklist) (checklist in [PHASE1C_CHECKLIST.md](PHASE1C_CHECKLIST.md#2-repo-aware-clean-chroot-builds-scriptsrepo-buildsh))
- [ ] Host `[lithos]` repo (GitHub Releases `repo-x86_64` refreshed 2026-12-29 with 22 assets and obsolete `0.2.0-1` assets removed per ADR-0013; an external mirror/object-storage plan for ISOs — GitHub Releases caps assets at 2 GiB and the minimal ISO already exceeds that — remains pending)
- [ ] Update `iso/pacman.conf` and `iso/packages.x86_64.*` to install Lithos components **from `[lithos]`** — wiring and both package lists are in-tree with disposable build keyring (`scripts/build-iso.sh`/`scripts/prepare-build-keyring.sh`); minimal and full serial ISOs built and passed 22-check QEMU BIOS/UEFI smoke 2026-12-29 (checklist in [PHASE1C_CHECKLIST.md](PHASE1C_CHECKLIST.md#3-lithos-iso-wiring-and-verification))
- [ ] Strictly isolate `iso/airootfs/` to **live-only** overlays (live user, `NOPASSWD` sudo, `pacman-init`, archiso hooks, live SDDM banner) and flip canonical shared assets into `packages/`/`configs/` — canonical flip and 13-file live-only allowlist are in-tree; minimal and full refreshed-repo QEMU verification passed 2026-12-29 (checklist in [PHASE1C_CHECKLIST.md](PHASE1C_CHECKLIST.md#1-canonical-source-flip-isoairootfs-becomes-live-only))

### Exit Gate
- Every Lithos-branded file on a system comes from an installed pacman package (`pacman -Qo`)
- `pacman -Syu` cleanly upgrades a Lithos package from `[lithos]` with valid GPG signature (`SigLevel = Required DatabaseOptional`)
- `tools/lithpkg/lithpkg.py` duplicate copy in `iso/airootfs/` is deleted
- `namcap` reports zero critical errors on all PKGBUILDs

---

## Phase 2 — Production Installer (Calamares + Btrfs/LUKS2 + Offline/Online)

**Goal**: Make installing Lithos to disk genuinely match **EndeavourOS / CachyOS** — branded, reliable, safe, and carrying over full Lithos identity, desktop, tools, and defaults.

> **Phase 2A foundation and Phase 2B-1 package sources implemented in-tree
> (unit-tested; packages not yet clean-chroot published or ISO-wired):**
> [INSTALLER_DESIGN.md](INSTALLER_DESIGN.md) remains the full Phase 2 contract.
> Phase 2A adds the pure core under
> `installer/calamares/modules/lithos_installer/` (Offline default/Online
> policy, Btrfs `@/@home/@log/@pkg/@snapshots` + `zstd:3` + `noatime` and ext4
> layout rendering, LUKS2 `crypttab`/cmdline/initramfs rules, `firewalld` zone
> XML, opt-in `paru`, fail-closed cleanup, selected-username
> validation/reservation, and the standalone/Calamares `lithos_verify`
> invariant gate), plus `settings.conf`, `users.conf`, `removeuser.conf`,
> branding, job wrappers, and offline pytest coverage. Phase 2B-1 adds
> pre-publication `lithos-calamares` and `lithos-calamares-config` PKGBUILDs.
> `iso/packages.x86_64.minimal` lists `firewalld` for the Offline payload
> requirement, but `iso/` has not been rebuilt and the live installer wiring is
> unchanged. Calamares is absent from the official Arch repositories; the
> pinned upstream `v3.3.14` build options, dependency checks, signature status,
> and Phase 2B-2 clean-chroot gates are documented in
> [CALAMARES_PACKAGING.md](CALAMARES_PACKAGING.md). No Phase 2 install
> deliverable below is end-to-end complete yet; publication, live ISO wiring,
> and QEMU install verification remain Phase 2B-2.

### Deliverables
- [ ] Package `lithos-calamares` & `lithos-calamares-config` in `packages/`
  - Phase 2B-1: availability checked (not in official Arch repos), pinned `v3.3.14` source/checksum, PKGBUILDs, `.SRCINFO`, config packaging, installed-layout tests, and CI `--skip lithos-calamares` smoke policy are implemented in-tree; independent `.asc` UID verification, clean-chroot builds, signing, and publication remain pending in Phase 2B-2
- [ ] Implement **Offline Install** mode (copies curated live Plasma 6 system without needing internet — fast & rock-solid)
  - Phase 2A: Offline default policy, required-payload gate (nine `[lithos]` packages + `firewalld`), selected-username validation/reservation, fail-closed cleanup, and verifier implemented/unit-tested; `firewalld` added to the minimal ISO package list; SquashFS extraction, ISO rebuild, and ISO/launcher wiring pending
- [ ] Implement **Online Install** mode (netinstall via `pacstrap`/Calamares `netinstall` module — chooses DE/WM, kernel, shell, browser, dev tools, office, gaming packs)
  - Phase 2A: Online package-group selection, `firewalld` requirement, and strictly opt-in `paru` policy implemented/unit-tested; netinstall execution and GUI pending
- [ ] Disk partitioning & filesystem presets:
  - **Btrfs** (default, with `@`, `@home`, `@log`, `@pkg`, `@snapshots` subvolumes, `zstd:3` compression, `noatime`) — layout validation and fstab/cmdline rendering implemented/unit-tested; disk partitioning execution pending
  - **ext4** (classic option) — layout validation/rendering implemented/unit-tested; disk partitioning execution pending
  - Optional **LUKS2 full-disk encryption** (with proper `/etc/crypttab` + bootloader integration) — layout/crypttab/cmdline/`sd-encrypt` validation implemented/unit-tested; partitioning/boot execution pending
  - Swap: `zram-generator` default + optional swapfile/partition — pending
- [ ] Bootloader choice: **systemd-boot** (recommended default on UEFI, EndeavourOS-style) and **GRUB** (BIOS fallback + UEFI Btrfs snapshot menu via `grub-btrfs`)
  - Phase 2A: deterministic target loader config/entry rendering plus `bootctl`/`grub-mkconfig`/initramfs command orchestration implemented/unit-tested; binary installation and snapshot menu integration pending
- [ ] Hardware-aware post-install module (in Calamares `shellprocess` / Python job):
  - Detect CPU microcode (`intel-ucode` / `amd-ucode`) — pending
  - Detect GPU (Intel / AMD / NVIDIA) and install right driver stack — pending
  - Detect VM (QEMU/KVM, VirtualBox, VMware) and enable guest tools — pending
  - **Never copy live-only files**: strip `NOPASSWD` sudo, delete `lithos` live user (and reject `lithos` as the selected login name), remove `pacman-init.service`, regenerate `/etc/machine-id`, reset SDDM config (no live password hint, no autologin unless user checked it) — fail-closed cleanup and verifier implement all listed checks (offline-tested); execution via packaged Calamares/live ISO pending
- [ ] Keep `lithos-install` pointing to Calamares on GUI, with optional `--cli` fallback pointing to a **Lithos-configured** `archinstall` profile (for SSH/headless installs) — live ISO still launches stock `archinstall`; wiring pending

### Exit Gate
- Clean install succeeds end-to-end in **QEMU UEFI (systemd-boot + Btrfs + LUKS2)** and **QEMU BIOS (GRUB + ext4)**
- First boot after removing ISO shows branded Plymouth → branded SDDM (NO live creds banner) → Plasma 6 Wayland with user's created account, standard `sudo` password prompt, working network, `lithpkg doctor` healthy, and `pacman -Syu` clean
- Freshly installed system survives a full rolling `pacman -Syu` upgrade and reboot

---

## Phase 3 — Daily-Driver OS Experience (EndeavourOS Parity)

**Goal**: Everything that makes a user say *"this feels like a real, thoughtful, maintained distro."*

### Deliverables
- [ ] **Lithos Welcome** app (`tools/lithos-welcome`, Qt6/QML or Rust+GTK4/Slint):
  - First-boot greeting (checkbox to disable autostart)
  - Quick actions: Update system, Rank mirrors (`reflector` or `rate-mirrors`), Choose/manage drivers, Install curated software bundles, Launch `lithos-assistant`, System docs/troubleshooting
- [ ] **Lithos Assistant / Doctor** (`tools/lithos-doctor` + GUI wrapper):
  - One-click mirror ranking, orphan cleanup, pacman cache retention (`paccache`), broken service check, keyring repair, `btrfs` scrub/balance check, boot entry check, log bundle generator (`lithos-bugreport` with **automatic secret redaction** for forums/GitHub issues!)
- [ ] **Btrfs Snapshot & Rollback** out of the box:
  - `snapper` + `snap-pac` (automatic pre/post snapshots on every pacman upgrade!) + `grub-btrfs` / `btrfs-assistant` (or Limine snapshots if evaluated)
- [ ] **Sane Desktop & System Defaults**:
  - `zram-generator` (fast compressed RAM swap)
  - `firewalld` enabled by default with safe desktop defaults on installed systems (ADR-0011)
  - `fstrim.timer`, `paccache.timer`, `systemd-timesyncd`, `systemd-oomd` (or earlyoom tuned safely)
  - Printing (`cups` + `system-config-printer` / optional toggle in installer)
  - Media codecs, fonts (emoji, CJK, programming fonts), archive tools, `xdg-user-dirs`
  - Power management (`power-profiles-daemon` / laptop battery care notes)
  - Clean KDE Plasma 6 layout, keyboard shortcuts, Dolphin defaults, Spectacle, discover/Flatpak integration notes
- [ ] **Upgrade `lithpkg`**:
  - Clean separation: pacman + Flatpak + opt-in AUR adapter `paru` packaged in `[lithos]` (ADR-0010; **never** silently installed or invoked)
  - `--json` machine-readable output for GUI/AI integration
  - Snapper/transaction awareness & clearer error recovery hints (e.g. `.pacnew` diff helper via `pacdiff`)
  - Honest local `.pkg.tar.*` guidance or explicit `lithpkg install-local` wrapper calling `pacman -U`

### Exit Gate
- A non-contributor friend can install Lithos, update mirrors, install apps, break something in an update, **roll back from the boot menu**, and recover without reading Arch Wiki for 3 hours
- `lithos-bugreport` produces a clean, redacted diagnostic tarball
- Automated tests cover `lithpkg` and `lithos-doctor` checks

---

## Phase 4 — Performance & Hardware Excellence (CachyOS Parity)

**Goal**: Differentiate Lithos technically with measured, real performance and first-class hardware support — **never** cargo-cult tweaks.

### Deliverables
- [ ] **Hardware Detection Tool** (`lithos-hwdetect` / CHWD-style profiles):
  - Auto-detect Intel, AMD, NVIDIA (Turing+/open vs legacy), hybrid Optimus laptops (`switcheroo-control` / PRIME), Wi-Fi chipsets, Bluetooth, audio codecs, Thunderbolt, fingerprint readers
  - Re-runnable post-install CLI for GPU swaps
- [ ] **Kernel Strategy** (backed by benchmark ADR):
  - Default: Arch `linux` + optional `linux-lts` fallback (always installed or selectable in Calamares)
  - Optional **Lithos Performance Kernel** (`linux-lithos` built in CI: e.g. BORE/EEVDF tuning, `x86_64-v3` option, `scx` sched-ext support, `zstd` modules, thinLTO if benchmarked worthwhile)
  - Do **not** blindly claim faster performance: publish reproducible benchmark script + numbers (`sysbench`, `phoronix`, boot time via `systemd-analyze`, frame pacing)
- [ ] **Optional `x86_64-v3` / Optimized Package Tier** (only if Phase 1 repo infra has stable CI capacity):
  - Keep base `x86_64` compatible everywhere; opt-in `v3` repo detected by CPU flags (`ld.so --help`)
- [ ] **System Tuning Package** (`lithos-settings`):
  - Evidence-based `sysctl`, `udev` I/O schedulers (NVMe vs SATA SSD vs HDD), `ananicy-cpp` (optional toggle, tested), PipeWire low-latency defaults, gaming meta-package (`steam`, `gamemode`, `mangohud`, `gamescope`, `wine` — opt-in in installer)
- [ ] **Wayland & Display Polish**:
  - SDDM Wayland greeter migration test (when stable on target GPUs/QEMU)
  - Fractional scaling, HDR (where supported), multi-monitor persistence, screen sharing portals

### Exit Gate
- Verified boot & desktop on **at least 3 real physical hardware profiles** (e.g., Intel laptop, AMD desktop/laptop, NVIDIA/hybrid GPU system)
- Published benchmark comparison: stock Arch vs Lithos default vs Lithos performance kernel
- Zero unmeasured placebo kernel flags or risky `sysctl` overrides

---

## Phase 5 — Security, Live Persistence & Secure Boot

**Goal**: Close the remaining production-readiness gaps for real-world deployment.

### Deliverables
- [ ] **Live USB Persistence**:
  - Archiso `cow_label=` / persistent ext4 partition option in GRUB/Syslinux menus (plus helper script `scripts/make-live-usb.sh` to create a Ventoy- or dd-compatible USB with optional persistence partition)
- [ ] **Secure Boot Support**:
  - Documented ADR choosing between **self-enrollment (`sbctl` post-install)** vs **signed Shim** (note: Microsoft UEFI CA shim signing has legal/process overhead; `sbctl` + UKI works reliably on personal hardware first)
  - Optional UKI (`systemd-stub` / `mkinitcpio` UKI preset) generation for installed systems
  - Live ISO Secure Boot path (evaluated & tested in OVMF Secure Boot VM)
- [ ] **System Hardening Baseline**:
  - AppArmor evaluation & decision ADR (default-on with tested profiles vs opt-in)
  - LUKS2 + TPM2 auto-unlock guide/tool (opt-in, with recovery key mandatory)
  - Hardened `systemd` unit checks (`systemd-analyze security`) on Lithos-shipped services
- [ ] **Ventoy & Multi-Boot Compatibility Matrix**:
  - Test direct `dd`, Rufus/BalenaEtcher, Ventoy normal mode, Ventoy GRUB2 mode on real UEFI & legacy BIOS firmware

### Exit Gate
- Live persistence survives reboot in QEMU & physical USB
- Secure Boot OVMF test passes with documented enrollment flow
- Security audit checklist in `SECURITY.md` updated to reflect verified state

---

## Phase 6 — Release Engineering, CI/CD & Production QA

**Goal**: Reproducible, hands-off, trustworthy releases.

### Deliverables
- [ ] **Automated CI** (GitHub Actions / self-hosted Arch runner):
  - Static checks (`make check`, `shellcheck`, `ruff`, `pytest`, `qmllint`, `grub-script-check`, `namcap`) — ruff lint/format and existing static/unit checks run in CI and passed for the 2026-12-29 refresh; Phase 2A extends checks/tests to `installer/` (AST/ruff, YAML parsing, offline installer tests); minimal and full ISO QEMU BIOS/UEFI smoke passed (including no failed systemd units and live `pacman -Syu`), while full Plasma-login/manual visual checks, offline custody, and production checks remain pending
  - Automated PKGBUILD build & repo check — CI runs `scripts/package-smoke.sh --skip lithos-calamares` (`--local` lightweight package build, throwaway-key signing, `cp -L` staging, pinned `repo-publish-check.sh`); the heavy Calamares package and real clean-chroot builds remain host-pending
  - Nightly/weekly ISO build + **automated QEMU BIOS & UEFI smoke tests** (serial console assertions + screenshot capture artifacts)
- [ ] **Signed Release Pipeline**:
  - Tag-triggered release (`v1.0.0`, `v1.1.0`, ...)
  - Generates `lithos-<ver>-x86_64.iso`, `.sha256`, `.sig` (detached GPG), `pkglist.txt` (exact package versions SBOM/manifest), and release notes changelog
  - Publishes checksums + GPG fingerprints
  - Respects GitHub Releases' 2 GiB per-asset limit (ADR-0013) or publishes ISO assets via external mirror/CDN
- [ ] **Physical Hardware QA Matrix**:
  - Standardized test checklist covering: UEFI, Legacy BIOS, Secure Boot, Wi-Fi/Ethernet, Bluetooth, Suspend/Resume, Audio/Mic, GPU acceleration, Installer (Btrfs+LUKS2, ext4), Snapshot rollback, Rolling upgrade after 30 days
- [ ] **Website / Download / Mirror Hygiene** (when going public):
  - At least 2 independent HTTPS mirrors for `[lithos]` repo and ISO downloads
  - Clear issue templates, support forum/Matrix/Discord, status/news feed (EndeavourOS-style arch news warnings before breaking updates!)

### Exit Gate — "Lithos Linux 1.0 Production Ready"
- All Phase 0–6 exit gates met
- Reproducible release built & signed by pipeline (zero manual edits)
- At least one full 30-day real daily-driver dogfooding cycle with no unrecoverable breakage

---

## Phase 7 — Flavours & Ecosystem (Ongoing)

- [ ] Additional desktop flavours via Calamares online profiles & optional ISOs:
  - **Plasma 6** (flagship, already started)
  - **Hyprland** (keyboard-driven tiling Wayland flavour)
  - **COSMIC** or **GNOME** (optional once mature/requested)
  - **Server / Minimal CLI** (headless image)
- [ ] **Lithos News & Update Notifier** (warns users of Arch manual interventions before `pacman -Syu`)
- [ ] Community packaging guidelines & contributor onboarding

---

## Track B — Transition to Scratch Rust OS (Separate Repository)

Do **not** build the scratch Rust OS inside this repository. Once Lithos Linux reaches **Phase 2 or Phase 3** (giving you a rock-solid daily-driver Linux dev environment built by *you*), initialize a fresh repo (e.g., `lithos-kernel` or `lithos-os`).

See the complete technical blueprint in **[RUST_OS_BRIDGE.md](RUST_OS_BRIDGE.md)**:
- R0: Dev environment & UEFI `no_std` boot ("Hello VGA/Framebuffer/Serial")
- R1: GDT, IDT, Exceptions, PIC/APIC, Timer, Keyboard
- R2: Physical Memory Manager, 4-level Paging, Virtual Memory, Kernel Heap
- R3: ACPI, SMP multi-core bring-up, Preemptive Scheduler & Context Switching
- R4: Syscall ABI, Ring 3 Userspace, ELF Loader, Process Isolation
- R5: VFS, Storage Driver (AHCI/NVMe/virtio-blk), Filesystem, IPC
- R6: Framebuffer/VirtIO-GPU Compositor & Userspace Shell/Coreutils
- R7: Networking (virtio-net + TCP/IP), Security & Self-Hosting Goals
