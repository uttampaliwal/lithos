# Architecture Decision Records (ADRs)

Concise records of major technical decisions for Lithos. Status values: **Accepted**, **Proposed**, **Superseded**.

To change an **Accepted** decision, add a new ADR that supersedes it rather than silently reversing it.

---

## ADR-0001: Arch Linux Rolling Base + Signed Custom `[lithos]` Repo
- **Status**: Accepted
- **Context**: Lithos needs fresh kernels, Plasma 6, Mesa/Vulkan, broad hardware support, and manageable maintenance for a small team.
- **Decision**: Base on official Arch Linux repositories (`core`, `extra`, `multilib`) plus a small, GPG-signed `[lithos]` repository for Lithos-specific branding, configs, tools, installer assets, and optional kernel.
- **Alternatives rejected**:
  - *Debian/Ubuntu base*: slower desktop/kernel stack, weaker fit with rolling Plasma 6 & CachyOS-style goals.
  - *Pure archiso respin with no repo*: cannot deliver Lithos updates to installed systems; forces copy-hack installers.
- **Consequences**: Must maintain GPG key hygiene, clean chroot builds (`devtools`), and watch Arch manual-intervention news.

## ADR-0002: PKGBUILD-First Distribution (Shrink `iso/airootfs/` to Live-Only)
- **Status**: Accepted (enforced starting Phase 1)
- **Context**: Currently branding, skel, `lithpkg`, SDDM theme, and Plymouth theme live as loose files inside `iso/airootfs/` and `customize_airootfs.sh`, causing duplication and preventing installed systems from receiving clean updates.
- **Decision**: Package every installed-system component as a `PKGBUILD` in `packages/` served from `[lithos]`. Reserve `iso/airootfs/` exclusively for live-medium concerns (`lithos` live user, `NOPASSWD` sudo, `pacman-init`, `archiso` hooks, live login hint).
- **Consequences**: Initial setup effort in Phase 1 pays off massively in installer cleanliness, upgradeability, and zero drift.

## ADR-0003: Calamares as Primary Graphical Installer (+ `archinstall` CLI Fallback)
- **Status**: Accepted (implementation in Phase 2)
- **Context**: Stock `archinstall` installs vanilla Arch and provides weak desktop branding/onboarding for users expecting EndeavourOS/CachyOS usability.
- **Decision**: Adopt **Calamares** as the flagship GUI installer supporting both Offline (fast copy of curated Plasma 6 image) and Online (netinstall component selection) modes. Keep `lithos-install --cli` wrapping a Lithos-configured `archinstall` profile for headless/SSH installs.
- **Alternatives rejected**:
  - *Custom installer from scratch*: high risk of data loss bugs (partitioning/LUKS/EFI); poor ROI before distro is mature.
  - *Stock `archinstall` only*: does not meet EndeavourOS/CachyOS UX bar.
- **Consequences**: Must maintain `lithos-calamares-config` across Calamares/Qt6 updates.

## ADR-0004: Default Filesystem & Bootloader Strategy
- **Status**: Accepted (implementation in Phase 2)
- **Context**: Rolling-release users need safe rollback after bad updates, plus modern UEFI simplicity and legacy BIOS compatibility.
- **Decision**:
  - Default filesystem: **Btrfs** with standard subvolumes (`@`, `@home`, `@log`, `@pkg`, `@snapshots`), `zstd:3`, `noatime`, plus `snapper` + `snap-pac`. Offer **ext4** and **LUKS2** encryption.
  - Bootloader: **systemd-boot** default on UEFI (simple, fast, Arch-idiomatic) and **GRUB** for BIOS. Also support **GRUB on UEFI** as a first-class option for Btrfs snapshot boot and rollback via `grub-btrfs`. Evaluate **Limine** later if snapshot-boot on unified loader becomes simpler.
- **Consequences**: Calamares partitioning presets and post-install hooks must handle both bootloaders cleanly and be tested in CI QEMU.

## ADR-0005: Desktop Strategy — Plasma 6 Wayland Flagship, Flavours Later
- **Status**: Accepted
- **Context**: Supporting 5 desktops early explodes QA surface and delays core installer/repo maturity.
- **Decision**: **KDE Plasma 6 (Wayland)** is the flagship desktop until Phase 6 completes. SDDM stays on `DisplayServer=x11` greeter for stability until SDDM Wayland greeter passes hardware testing. Additional flavours (Hyprland, COSMIC/GNOME, Server) enter in Phase 7 via Calamares online profiles.
- **Consequences**: Faster path to a rock-solid daily driver; clean modular `lithos-desktop-<flavour>` meta-packages enable expansion later.

## ADR-0006: `lithpkg` Scope & Honesty Contract
- **Status**: Accepted
- **Context**: Many hobby distros ship deceptive wrappers claiming universal `.deb`/`.rpm`/`.snap` support.
- **Decision**: `lithpkg` is an honest, minimal front-end over **pacman** and **Flatpak** (with optional opt-in AUR adapter in Phase 3, never silently forced). Unsupported formats (`.deb`, `.rpm`, `.lpk`, `.snap`) fail explicitly with clear migration guidance.
- **Consequences**: High user trust, predictable debugging, zero silent breakage of the pacman database.

## ADR-0007: Live-Only vs. Installed Security Boundary
- **Status**: Accepted
- **Context**: Live media needs `lithos:lithos` and `NOPASSWD: ALL` for frictionless testing; copying those to disk would be a severe security vulnerability.
- **Decision**: Strict hard separation. Installed systems **never** receive live credentials, `NOPASSWD` sudo, `pacman-init.service`, tmpfs keyring mounts, live login hint banners, or `LocalFileSigLevel = TrustAll`.
- **Consequences**: Installer post-install verification tests MUST explicitly assert these live artifacts do not exist on target disk.

## ADR-0008: Evidence-Based Performance Tuning & Secure Boot Path
- **Status**: Accepted
- **Context**: CachyOS-style performance requires real engineering, not copy-pasted placebo `sysctl`/compiler flags. Secure Boot shim signing requires legal/Microsoft CA onboarding not feasible in Alpha.
- **Decision**:
  - Performance tweaks and any `linux-lithos` kernel require published reproducible benchmarks before becoming defaults.
  - Secure Boot starts with documented `sbctl` + optional UKI self-enrollment (Phase 5) before considering external shim signing.
- **Consequences**: Honest, reproducible engineering; clear upgrade path later.

## ADR-0009: Complete Separation of Future From-Scratch Rust OS
- **Status**: Accepted
- **Context**: The user's long-term vision includes a completely from-scratch OS written in Rust. Mixing `no_std` kernel code, bootloaders, and OS images inside an Archiso Linux distro repo creates conflicting toolchains, CI, licensing/design goals, and AI context pollution.
- **Decision**: Build the from-scratch Rust OS in a **separate repository** (e.g. `lithos-os` / `lithos-kernel`), starting once Lithos Linux is a stable daily driver (Phase 2/3+). Track the handoff blueprint in [RUST_OS_BRIDGE.md](RUST_OS_BRIDGE.md).
- **Consequences**: Both projects stay focused, professional, and easy for humans and AI agents to navigate.

## ADR-0010: Opt-In AUR Support via `paru` Built in `[lithos]`
- **Status**: Accepted
- **Context**: Some users need AUR packages, but Lithos must not silently execute arbitrary AUR build scripts during ISO builds or force an AUR helper on every installed system.
- **Decision**: Build **`paru`** from a reviewed PKGBUILD and publish it in the signed `[lithos]` repository as an explicitly opt-in package. It is never installed by default, invoked implicitly by `lithpkg`, or used during ISO builds; users opt in deliberately.
- **Consequences**: The `[lithos]` repository must track and rebuild `paru` updates like other first-party packages. ISO builds remain limited to official Arch repositories plus `[lithos]`, and `[lithos]` preserves the clean AUR opt-in boundary described in ADR-0006.

## ADR-0011: Default Firewall — `firewalld` on Installed Systems
- **Status**: Accepted
- **Context**: Desktop users need a safe default firewall without manual setup, and the choice should be explicit instead of shipping multiple unused firewall packages.
- **Decision**: **`firewalld`** is the default firewall on **installed** systems, enabled with a safe desktop profile by the installer. It is not part of the live ISO's default runtime path unless needed.
- **Consequences**: The Phase 2/3 installer must enable `firewalld.service`, ship safe default zone rules that work with NetworkManager, and cover the enabled state in install verification. Until then, [SECURITY.md](../SECURITY.md) records the current Alpha gap honestly.

## ADR-0012: Distro Versioning — SemVer During Alpha, CalVer Later
- **Status**: Accepted
- **Context**: The pre-production ISO previously carried version `1.0.0`, which overstated maturity. A clear scheme is needed for alpha snapshots and future releases.
- **Decision**: Use **SemVer** for the distro/ISO starting at **`0.2.0`** during the Alpha phase (`0.2.0`, `0.3.0`, ..., up to `1.0.0`). Revisit and migrate to **CalVer** (for example `YYYY.MM`) via a superseding ADR once the release cadence is established. Tool and package versions remain independent (for example `lithpkg` keeps its own version).
- **Consequences**: All distro identity strings (`iso/profiledef.sh`, `Makefile`, `/usr/lib/os-release`, GRUB/SDDM UI, docs) stay synchronized at `0.2.0`. `lithpkg`'s `__version__` is not tied to the distro version.

## ADR-0013: GitHub Releases as Initial Hosting & 2 GiB Asset Limit
- **Status**: Accepted
- **Context**: Lithos needs low-cost initial hosting for signed `[lithos]` repository artifacts, checksums, and release metadata, but GitHub Releases imposes a **2 GiB per-asset limit**. The current minimal ISO already exceeds that limit at roughly 2.1 GiB.
- **Decision**: Use **GitHub Releases** for initial repository packages, metadata, checksums, and signatures. Do **not** assume full ISO assets can be hosted there: plan an external HTTPS mirror/object-storage/CDN path (for example Cloudflare R2 or a static mirror) or verified split/compressed delivery before public ISO releases.
- **Consequences**: Phase 1/6 release tooling must check asset sizes against the 2 GiB limit, keep checksums and signatures published with release notes, and never publish truncated assets. GitHub Releases serves assets as flat filenames under `.../releases/download/<tag>/` (no nested `/$repo/os/$arch` paths) and does not preserve symlinks, so repo publication must upload regular-file copies of `lithos.db`/`lithos.files` and signatures and point the mirrorlist at the flat URL (or use a static/object-storage mirror for nested paths). GitHub Releases remains suitable for smaller repository artifacts and metadata.

## ADR-0014: Phase 1 Local-Repo Packaging Boundaries (Batch 1B)
- **Status**: Accepted
- **Context**: Batch 1B packages desktop/theme/mirrorlist scaffolding without production GPG keys, repository hosting, or the Phase 1C ISO switchover. Several choices affect installed-system safety and packaging ownership.
- **Decision**:
  - **SDDM live hint gating**: `lithos-sddm-theme` ships `theme.conf` with `showLiveHint=false`. The live ISO enables the hint and live subtitle through a live-only `/usr/share/sddm/themes/lithos/theme.conf.user` overlay (SDDM merges `theme.conf.user` over `theme.conf`). The package never ships `theme.conf.user`; QML reads `config` as a `QVariantMap` with safe string/bool parsing.
  - **Config ownership**: `lithos-sddm-theme` does not own `/etc/sddm.conf` or `/etc/sddm.conf.d/` (activation via drop-in is documented). `lithos-plymouth-theme` does not own `/etc/plymouth/plymouthd.conf`, which belongs to the `plymouth` package and is the only file Plymouth reads (activation via `plymouth-set-default-theme -R lithos` or installer/hook is documented).
  - **Placeholder mirrorlist**: `lithos-mirrorlist` ships `/etc/pacman.d/lithos-mirrorlist` in `backup=()` with only commented placeholders and **no active `Server` lines** until Phase 1C provides real HTTPS hosting.
  - **Keyring spec only**: `lithos-keyring` remains a README/specification until a real offline-generated master/signing key's public export and fingerprint are provided. No production, placeholder, or test private keys are committed.
  - **Local dev builds**: `scripts/repo-build.sh --local` runs `makepkg --nodeps --noconfirm` so local builds work without sudo/installing runtime dependencies; clean-chroot builds remain authoritative for dependency validation.
- **Consequences**: Installed systems cannot show live credentials by accident; the live ISO retains its credentials via an explicitly live-only overlay. Package file ownership avoids conflicts with base packages. Production signing, keyring packaging, mirror hosting, and the canonical source flip (`iso/airootfs/` to live-only) are deferred to Phase 1C as planned.

## ADR-0015: Public `lithos-keyring` Package and Trust Root
- **Status**: Accepted (supersedes the "Keyring spec only" decision in ADR-0014)
- **Context**: The maintainer generated a certify-only ed25519 master key with a limited-validity signing subkey and supplied the public export. The public keyring must ship in a pacman package without committing private keys or revocation certificates, and trust must survive routine signing-subkey rotation.
- **Decision**:
  - Ship only public keyring files in `packages/lithos-keyring/`: `lithos.gpg` (master `A47983A166F45DCE40B4F1023275A3B627D50F47` + signing subkey `B844C3EE96D7A210443B48417F863EF91417BE21`), `lithos-trusted` pinning the master fingerprint as `A47983A166F45DCE40B4F1023275A3B627D50F47:4:`, and an initially empty `lithos-revoked`. Install them under `/usr/share/pacman/keyrings/` with `depends=('pacman')` and no `backup` entries.
  - Include a guarded POSIX install scriptlet: `populate_lithos()` runs `usr/bin/pacman-key -l >/dev/null 2>&1` first and only then `usr/bin/pacman-key --populate lithos`; `post_install` and `post_upgrade` check for an executable `usr/bin/pacman-key` before calling it.
  - Keep private keys, revocation certificates, and passphrases out of git; the offline key ceremony and rotation/revocation policy live in `packages/lithos-keyring/README.md`.
- **Consequences**: New signing subkeys certified by the same offline master remain trusted after keyring updates. Before production signing, the maintainer must verify offline generation and secure offline backups of the secret key and revocation certificate. Repository hosting, real mirror URLs, and ISO wiring remain Phase 1C work.

## ADR-0016: Phase 1C Canonical Sources, `[lithos]` ISO Wiring, and Build-Only Keyring
- **Status**: Accepted
- **Context**: Phase 1C flips installed-system assets out of `iso/airootfs/`, wires the signed `[lithos]` repository into the ISO, and must keep builds and verification independent of the maintainer's offline private signing key.
- **Decision**:
  - **Canonical sources**: Shared installed-system assets live as regular files inside their owning package directories `packages/`; the only package symlink is `packages/lithpkg/lithpkg.py -> ../../tools/lithpkg/lithpkg.py`. `iso/airootfs/` is restricted to the documented 13-file live-only allowlist (live credentials/sudoers, live pacman config/mirrorlist/hook, `pacman-init.service` and tmpfs keyring mount, archiso mkinitcpio hook, live Plymouth/SDDM config and `theme.conf.user`, `customize_airootfs.sh`, and `lithos-install`).
  - **Active mirrorlist**: `lithos-mirrorlist` `0.2.0-2` ships an active HTTPS `Server = https://github.com/uttampaliwal/lithos/releases/download/repo-x86_64` line for the flat GitHub Releases `repo-x86_64` repository (per ADR-0013/ADR-0015); published metadata/packages are dereferenced regular files.
  - **ISO wiring**: `iso/pacman.conf` and live `/usr/share/lithos/config/pacman.conf` enable `[lithos]` with `SigLevel = Required DatabaseOptional` (build-time explicit HTTPS server; live `/etc/pacman.d/lithos-mirrorlist` include). Both ISO package lists install all nine packages from `[lithos]`. Live `pacman-init.service` initializes the tmpfs keyring and populates `archlinux` + `lithos` keys.
  - **Build-only keyring**: `scripts/prepare-build-keyring.sh` creates a disposable keyring/GPGDir containing the Arch Linux public keyring and public `packages/lithos-keyring/lithos.gpg` plus an ephemeral local pacman master key (never production keys). `scripts/build-iso.sh` passes the generated config to `mkarchiso -C` and cleans up on exit; `make build` delegates to it.
- **Consequences**: No production private signing key is needed to build or verify the ISO (a negative `mkarchiso` run with unsigned packages failed at install time), and signed `[lithos]` packages are verified with `SigLevel = Required DatabaseOptional`. The published signed `repo-x86_64` release was refreshed on 2026-12-29 with the combined Phase 1C + Riven Crest release train (`lithos-mirrorlist` and the five rebranded packages at `0.2.0-2` plus three unchanged baseline packages, 22 assets total; obsolete `0.2.0-1` assets removed); both the minimal and full serial ISOs passed the 22-check QEMU BIOS/UEFI smoke tests, including no failed systemd units and live `pacman -Syu` syncing `[lithos]`. Remaining maintainer steps recorded in [PHASE1C_CHECKLIST.md](PHASE1C_CHECKLIST.md) include full Plasma-login and manual GRUB/Plymouth visual checks, offline secret-key/revocation custody verification, and the archive-level `namcap` follow-up.
