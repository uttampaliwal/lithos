# Lithos Installer Design (Phase 2)

**Status: Phase 2A installer foundation and Phase 2B-1 package sources
implemented in-tree; clean-chroot publication, live ISO wiring, and
partition/Online GUI flows pending.** The current live ISO still ships a
launcher for stock `archinstall`. Phase 2A adds the pure installer core
(`installer/calamares/modules/lithos_installer/`, including selected-username
validation/reservation), Calamares job wrappers (`lithos_postinstall`,
`lithos_verify`), standalone CLIs, `settings.conf`,
`users.conf`/`removeuser.conf`, branding, and offline pytest coverage described
below. Phase 2B-1 adds `packages/lithos-calamares/` and
`packages/lithos-calamares-config/`; they are pre-publication and are not yet
listed in the ISO package lists. `iso/packages.x86_64.minimal` lists
`firewalld` for the Offline payload requirement, but no ISO has been rebuilt
with it (see [CALAMARES_PACKAGING.md](CALAMARES_PACKAGING.md)). This document
remains the implementation contract for Phase 2 and lists the checks a
completed installer must pass.

Related documents: [DECISIONS.md](DECISIONS.md) (ADR-0003, ADR-0004, ADR-0007,
ADR-0010, ADR-0011), [STANDARDS.md](STANDARDS.md#6-calamares--installer-standards-phase-2),
[ROADMAP.md](ROADMAP.md#phase-2--production-installer-calamares--btrfsluks2--offlineonline),
[ARCHITECTURE.md](ARCHITECTURE.md), and [SECURITY.md](../SECURITY.md).

---

## 1. Goals and Non-Negotiable Constraints

The Phase 2 installer must:

1. Install a **branded, bootable Lithos system** from a graphical Calamares
   flow, without requiring the user to understand Arch chroot setup.
2. Support **Offline install** (no network; installs the curated live Plasma 6
   package set) and **Online install** (netinstall-style package selection from
   official Arch repositories + the signed `[lithos]` repository).
3. Offer **Btrfs** as the default filesystem with the snapshot subvolume layout
   from ADR-0004, **ext4** as a classic option, and optional **LUKS2**
   full-disk encryption.
4. Offer **systemd-boot** as the default UEFI loader and **GRUB** for BIOS and
   as a UEFI option. Boot-menu snapshot rollback support is scoped explicitly
   in section 5; it must not be claimed where not verified.
5. Detect CPU microcode, GPU, and virtual-machine environment and apply the
   appropriate package/configuration choices without breaking offline installs.
6. Enable **`firewalld`** on installed systems with safe desktop defaults
   (ADR-0011). `paru` is **opt-in only** (ADR-0010) and is never silently
   installed or invoked.
7. **Never copy live-only state to the target.** The live boundary from
   ADR-0007 is enforced by explicit cleanup plus a fail-closed post-install
   verifier (section 6). A target that fails any check must abort the install
   with a clear error — never silently succeed or auto-reboot.
8. Keep write access honest: disk partitioning/formatting only happens after
   the user confirms the target device and destructive summary in Calamares.
   No script may wipe a disk outside that confirmed flow.

### Phase 1C prerequisites

Phase 2 depends on Phase 1C being complete first:

- ISO consumes `[lithos]` packages instead of loose shared assets under
  `iso/airootfs/`; `iso/airootfs/` is strictly live-only.
- `lithos-keyring` contains the real public key; `lithos-mirrorlist` points at
  real HTTPS hosting; `[lithos]` is signed and verified with
  `SigLevel = Required DatabaseOptional`.
- Clean-chroot builds and the publication preflight
  (`scripts/repo-publish-check.sh`) pass for the packages the ISO installs.
- Canonical shared assets live in `packages/`/`configs/` (the Phase 1C source
  flip in [packages/README.md](../packages/README.md)).

Do not ship an installer that copies the current mixed `iso/airootfs/` tree to
disk before that separation is complete.

---

## 2. Planned Source Layout and Packaging

### Source tree

Phase 2A layout (implemented):

```text
installer/
├── calamares/
│   ├── settings.conf              # module sequence and branding selector
│   ├── branding/lithos/           # Calamares branding (colors, logo, strings)
│   ├── lithos_postinstall.py      # standalone cleanup/config/verify CLI
│   ├── lithos_verify.py           # standalone target invariant verifier CLI
│   └── modules/
│       ├── users.conf             # reserved live username, wheel sudo, no autologin
│       ├── removeuser.conf        # remove live `lithos` account before user creation
│       ├── lithos_installer/      # pure, offline-testable core
│       │   ├── accounts.py        # selected login-name validation + reserved names
│       │   ├── modes.py           # Offline/Online policy, firewalld, opt-in paru
│       │   ├── layout.py          # Btrfs/ext4/LUKS2 layout + generated configs
│       │   ├── firewall.py        # safe firewalld zone XML
│       │   ├── cleanup.py         # fail-closed cleanup/configuration
│       │   ├── verify.py          # fail-closed invariant verifier
│       │   └── errors.py          # shared installer error types
│       ├── lithos_postinstall/    # Calamares Python job wrapper
│       └── lithos_verify/         # Calamares Python job wrapper
└── README.md                      # implementation pointer and CLI/tests
```

Future Phase 2B+ modules (partition/GUI execution, Online netinstall UI,
hardware detection, and the optional `archinstall` CLI profile) build on this
foundation; do not assume the file names above are the only future modules.

- `packages/lithos-calamares/` now packages the pinned upstream Calamares
  v3.3.14 runtime. Calamares is absent from the official Arch repositories
  (checked 2026-12-29), so the PKGBUILD uses the pinned upstream release
  tarball with its verified SHA-256 and must be built in a clean chroot. AUR
  packages are never used during ISO builds. The verified dependencies,
  `.asc` status, CMake options, schema-check policy, and clean-chroot commands
  are recorded in [CALAMARES_PACKAGING.md](CALAMARES_PACKAGING.md).
- `packages/lithos-calamares-config/` installs the canonical files from
  `installer/calamares/` (config, branding, custom modules). It installs
  `settings.conf` to `/usr/share/calamares/`, module `.conf` files
  (`users.conf`, `removeuser.conf`, and future custom module configs) to
  `/usr/share/calamares/modules/`, custom Python job plugins under
  `/usr/lib/calamares/modules/`, and the pure core/CLI support under
  `/usr/lib/lithos-calamares/`. Package-local symlinks point back to the
  canonical installer tree and are dereferenced by `repo-build.sh`; no
  hand-maintained duplicate copies are allowed.
- Branding assets should reuse `lithos-branding` artwork where licensing and
  file formats allow; do not embed live-credential strings in UEFI/BIOS/Calamares
  branding.
- Phase 2A adds Python AST/ruff checks and JSON/YAML validation (including the
  installer descriptors) to `make check`/CI and installer unit tests to
  `make test-unit`; Phase 2B-1 adds the two package sources and offline
  package-layout tests, while clean-chroot builds remain the publication gate.

### Calamares branding

`branding/lithos/` (implemented against the pinned Calamares version's
branding API) sets:

- product name: `Lithos Linux`, version from `packages/lithos-branding/branding.json`
  (keep `make check` version synchronization in mind);
- colors/logo/background aligned with the SDDM/Plymouth Riven Crest branding
  (honoring the no-terracotta-below-48-px rule for small marks);
- sidebar/installer strings that describe Offline vs Online mode and warn that
  partitioning erases the selected disk.

The branding directory contains no credentials and no live-only hints.

---

## 3. Install Modes

### 3.1 Offline install (default, no network)

**Source of truth:** the pristine `airootfs.sfs` (the live SquashFS image) on
the ISO media, not the running live overlay. Copying the live overlay would
also copy `/run`, `/tmp`, logs, live-generated machine-id state, NetworkManager
connections, shell history, and other runtime artifacts. Using the pristine
image plus deterministic cleanup keeps the installed package database
consistent and limits what must be scrubbed.

**Flow:**

1. The Calamares summary confirms the target disk and that no network is
   required.
2. A Calamares unpack step (upstream `unpackfs` or a reviewed equivalent)
   extracts the pristine `airootfs.sfs` to the target root, or a dedicated
   offline payload is built and verified during the Phase 2 ISO build. The
   implementation must verify the chosen path copies only the root filesystem
   content and preserves permissions/ownership.
3. The cleanup/system modules (section 6) remove every live-only artifact,
   remove the `mkinitcpio-archiso` package cleanly with pacman, create the
   chosen user account(s), regenerate machine/SSH state and pacman keyrings,
   and rebuild initramfs plus the selected bootloader.

**Mandatory Offline target-chroot cleanup (fail closed):**

After unpacking the pristine image and before first boot, the installer must
perform these operations in the target chroot (the same checks run again in
`lithos_verify`):

- **Strip archiso hooks and rebuild initramfs:** remove
  `/etc/mkinitcpio.conf.d/archiso.conf` (and any other archiso drop-in),
  remove `mkinitcpio-archiso` with pacman
  (`pacman -Rns --noconfirm mkinitcpio-archiso`), assert it is absent from the
  target package database, write the normal installed-system
  `/etc/mkinitcpio.conf` hooks (no `archiso` or `archiso_loop_mnt`; use
  `systemd` + `sd-encrypt` when LUKS2 is enabled), and run `mkinitcpio -P` for
  every installed kernel after bootloader/kernel configuration. A failure to
  remove the package or regenerate initramfs aborts the install.
- **Remove live credentials and overlays:** delete
  `/etc/sudoers.d/lithos` (no `NOPASSWD` remains), delete the live `lithos`
  account/group and `/home/lithos`, ensure the target root password hash is
  locked (`!`/`*`) or set by the installer to a new password and never retains
  the live ISO root hash, remove
  `/usr/share/sddm/themes/lithos/theme.conf.user`, remove
  `pacman-init.service`/`etc-pacman.d-gnupg.mount` and their enablement links,
  and remove the copied live `/etc/machine-id`. Never copy live-only sudoers,
  the live `lithos` user/credentials/hashes, the live root password hash, or
  `theme.conf.user` into the target.
- **Enable the firewall:** the Offline ISO payload/package set must include
  `firewalld`; in the target chroot run `systemctl enable firewalld.service`
  and configure the safe desktop zone (section 7.4). If `firewalld` is
  missing from the offline payload, fail explicitly rather than silently
  skipping firewall enablement.

**Scope and honesty:**

- Offline installs the curated Plasma 6 system shipped on the ISO. It cannot
  install packages that are not present on the ISO (for example, a GPU driver
  or kernel option absent from the offline image). The UI must say so and point
  to Online install instead of pretending it can fetch packages.
- Offline install must not leave `mkinitcpio-archiso`, archiso hooks, the live
  `lithos` account, live passwords, `theme.conf.user`, or tmpfs keyring units
  on the target. The packaged `lithos-sddm-theme` default
  (`showLiveHint=false`) is used without the live overlay.
- Offline install still requires the same post-install verifier gate as Online
  install. If cleanup cannot prove a clean target, installation fails.

### 3.2 Online install (netinstall)

**Flow:**

1. Calamares netinstall pages (or a reviewed custom package-selection module)
   let the user choose a profile: default Plasma 6 desktop plus optional groups
   (kernel such as `linux-lts`, browser, development tools, office, gaming,
   extra fonts/codecs). The default profile always includes the Lithos packages:
   `lithos-branding`, `lithos-skel`, `lithos-desktop-kde`,
   `lithos-sddm-theme`, `lithos-plymouth-theme`, `lithos-hooks`,
   `lithos-mirrorlist`, `lithos-keyring`, `lithpkg`, and supporting Plasma 6
   packages.
2. Before `pacstrap`/package installation, initialize the live keyring (the
   live `pacman-init` does this) and verify the target pacman configuration
   uses official Arch repositories plus the signed `[lithos]` repository with
   `SigLevel = Required DatabaseOptional` and no `TrustAll`. Populate the target
   keyring with official Arch keys and the Lithos key before first boot.
3. Install packages into the target root using `pacstrap`/pacman in the target
   chroot with explicit failure checking. Logs go to the Calamares session log
   and an installer log on the target.
4. Run the same cleanup/configuration/bootloader/verifier jobs as Offline.
   There is no live-user copy in Online mode, so the cleanup job still runs as
   a mandatory assertion that none of the forbidden artifacts exist.
5. If the network fails mid-install, stop with a clear error and leave the
   target in a diagnosable state; do not auto-reboot into a half-installed disk.

**Package-selection rules:**

- `paru` is never in the default package list. It may only be installed when
  the user explicitly checks an opt-in "AUR helper (`paru`)" option (section
  7.5). `lithpkg` must not invoke `paru` implicitly.
- Packages are resolved from official Arch repositories + signed `[lithos]`
  only. No AUR helper runs during ISO build or during default installation.
- Optional groups must be validated against configured repositories in CI
  (`make check-packages`-style check) and must not silently drop unavailable
  packages; if an optional package disappears, fail or update the group
  definition explicitly.

### 3.3 `lithos-install` launcher

- `lithos-install` launches the graphical Calamares installer with elevation
  (via a graphical polkit prompt or `sudo` when invoked from a terminal).
- `lithos-install --cli` is the documented headless/SSH fallback and must point
  to a **Lithos-configured** `archinstall` profile (not stock default prompts).
  This profile is implemented in Phase 2 alongside the GUI and carries the same
  cleanup/verifier requirements where possible.
- Current behavior (stock `archinstall`) remains documented in
  [README.md](../README.md) until the Calamares implementation replaces it.

---

## 4. Calamares Module Pipeline (`settings.conf` plan)

The module names below are the planned full pipeline. Phase 2A ships
`settings.conf` using the upstream Calamares modules for the generic stages
plus custom `lithos_postinstall` (live cleanup, target configuration,
bootloader config regeneration, and initramfs rebuild) and `lithos_verify`
(fail-closed invariant gate). `settings.conf` selects `branding: lithos` and
runs them in this order. Every custom module takes the target root explicitly,
never assumes host `/`, logs its actions, and returns a fatal Calamares error
on failure (no silent `|| true` on critical steps).

| Stage | Module | Responsibility |
|-------|--------|----------------|
| 1 | `welcome` / `locale` / `keyboard` | Language, locale, keyboard; standard Calamares pages. |
| 2 | `lithos_partition` (planned; upstream `partition` in Phase 2A scaffold) | Target disk confirmation; GPT layout, optional LUKS2, Btrfs subvolumes or ext4, mount target root. |
| 3 | `removeuser` then `users` | `removeuser.conf` deletes the stale live `lithos` account from the target before `users.conf` creates the chosen account in `wheel` with password-required sudo. Calamares v3.3.14 supports only a global exec sequence (no per-module conditional execution), so `removeuser` runs in both Offline and Online installs; upstream `RemoveUserJob` logs a warning but returns success when `userdel` fails for an already-absent user, leaving `lithos_postinstall`/`lithos_verify` as the fail-closed live-account gate. `lithos` is reserved in `users.conf` (alongside Calamares' always-forbidden `root`/`nobody`), root password UI and autologin are disabled by default, and the custom wrappers read the selected username from Calamares global storage (falling back to module config `username`). |
| 4 | `summary` | Show target disk, encryption, filesystem, bootloader, install mode, package groups. |
| 5a | `unpackfs` (Offline) | Copy pristine live SquashFS root filesystem to target. |
| 5b | `pacstrap` job (Online; planned) | Install selected packages from official Arch + signed `[lithos]` into target. |
| 6 | `lithos_system` (implemented in Phase 2A `lithos_postinstall`) | Hostname/localtime/locale, target pacman config, `/etc/fstab`/`/etc/crypttab`, keyring setup, machine-id, SSH host keys, root account handling. |
| 7 | `lithos_cleanup` -> `lithos_postinstall` (implemented) | Remove live-only users/files/units/hooks/theme overlay; remove `mkinitcpio-archiso` cleanly; replace live configs. |
| 8 | `lithos_hardware` (planned) | Detect CPU microcode, GPU, VM; apply packages/config available in the chosen mode. |
| 9 | `lithos_systemd` (firewalld enablement implemented in `lithos_postinstall`; other services planned) | Enable target services (`sddm`, NetworkManager, `firewalld`, `fstrim.timer`, `snapper` timers/hooks, etc.) and configure zram. |
| 10 | `lithos_bootloader` (Phase 2A writes deterministic bootloader configs + runs `mkinitcpio -P`; disk/binary installer wiring planned) | Configure initramfs hooks for target root/encryption/Plymouth, run `mkinitcpio -P`, install/configure systemd-boot or GRUB, write kernel cmdline and snapshot integration. |
| 11 | `lithos_verify` (implemented) | Run the fail-closed target invariant checks from section 6. Any failure aborts installation before reboot. |
| 12 | `done` | Show completion; don't reboot automatically unless the user chooses. |

Ordering note: cleanup (7) runs **before** initramfs generation and bootloader
installation (10), so the target initramfs is built with normal Arch hooks and
never embeds `archiso`/`archiso_loop_mnt`. In the global exec sequence,
`removeuser` runs before `users`, and `users` runs before `lithos_postinstall`.
Because Calamares v3.3.14 has no per-module conditional execution, `removeuser`
also runs for Online installs and its upstream job returns success even when
`userdel` fails or the configured user is already absent; `lithos_postinstall`
always removes any remaining live `lithos` entries/home before verification,
and the wrappers pass the selected login name into the fail-closed verifier.

Phase 2A/2B-1 scope note: the core implements policy/checking/configuration
and is unit-tested against synthetic target trees; the package sources install
that core and the Calamares wrappers, but the packages have not yet been
clean-chroot built or wired into an ISO. The implementation still does not
execute partition formatting, Offline SquashFS extraction, Online package
installation, or user creation through a running Calamares session.
`iso/packages.x86_64.minimal` includes `firewalld` in its package list for the
Offline required-payload gate, but the ISO has not been rebuilt with that
change and live Calamares wiring remains Phase 2B-2.

---

## 5. Disk Layout, Btrfs, LUKS2, and Bootloaders

### 5.1 Partitioning presets

Exact sector sizes are finalized in the Phase 2 partition module; the design
constraints are:

- **UEFI (GPT):**
  - p1: EFI System Partition, FAT32, 1 GiB, mounted at `/boot` for
    systemd-boot (and for GRUB UEFI when a separate `/boot` is not required).
    It holds the bootloader, kernels, and initramfs. For a future UKI layout
    `/efi` can be used, but that is not required for the Phase 2 baseline.
  - p2: root partition, optionally wrapped in **LUKS2** (`cryptroot`),
    formatted Btrfs (default) or ext4.
  - Optional swap: **`zram-generator` by default**; optional disk swap
    partition only if the user enables it. Hibernation is not enabled by
    default (it requires matching resume configuration and swap sizing).
- **BIOS (GPT):**
  - p1: 1 MiB BIOS boot partition (GRUB core image).
  - p2: 1 GiB ext4 `/boot` (separate from the root), needed so GRUB can load
    kernels/initramfs even when the root is LUKS2-encrypted.
  - p3: root partition, optionally LUKS2-wrapped, Btrfs or ext4.

The installer only formats after the user confirms the target device and the
Calamares destructive-action summary. Existing partitions not selected must
not be touched. If the disk is too small for the chosen preset, fail with a
clear message before writing.

### 5.2 Btrfs subvolume layout (default)

For Btrfs root, create sibling subvolumes under the filesystem top level
(not nested inside `@`) and mount them as follows. All entries use
`compress=zstd:3` and `noatime` (plus the subvolume option):

| Subvolume | Mount point | Key mount options |
|-----------|-------------|-------------------|
| `@` | `/` | `subvol=@,compress=zstd:3,noatime` |
| `@home` | `/home` | `subvol=@home,compress=zstd:3,noatime` |
| `@log` | `/var/log` | `subvol=@log,compress=zstd:3,noatime` |
| `@pkg` | `/var/cache/pacman/pkg` | `subvol=@pkg,compress=zstd:3,noatime` |
| `@snapshots` | `/.snapshots` | `subvol=@snapshots,compress=zstd:3,noatime` |

Implementation requirements:

- Create the mount-point directories before mounting each subvolume; write
  `/etc/fstab` with explicit `subvol=` entries and the root subvolume options.
  Pass `rootflags=subvol=@,compress=zstd:3,noatime` on the kernel command line
  so the initramfs mounts the intended root before `fstab`.
- Keep `@home`, `@log`, `@pkg`, and `@snapshots` as siblings of `@` so rolling
  back `@` does not roll back user data or snapshots. Do not mount the Btrfs
  top level at `/`.
- Use `snapper` + `snap-pac` (packaged from official Arch repositories) with
  configuration for `/` snapshots; `snap-pac` creates pre/post snapshots on
  pacman transactions. Store snapshots in `@snapshots`/`/.snapshots`.
- Do not add `discard` mount option by default; enable `fstrim.timer` for
  periodic TRIM. Do not enable Btrfs quotas by default unless a tested Snapper
  feature requires it.
- The ext4 option is a straightforward ext4 root (plus separate `/boot`/ESP as
  above); it has no snapshot boot/rollback.

### 5.3 LUKS2 encryption (optional)

- When the user enables encryption, format the root partition with LUKS2
  (`cryptsetup luksFormat --type luks2`; use a strong KDF such as Argon2id
  defaults). The Btrfs/ext4 filesystem lives inside `/dev/mapper/cryptroot`.
- Use a passphrase supplied interactively by the user; no keyfile or recovery
  key is silently generated. The installer must warn the user to back up any
  LUKS header/recovery material they create; document the recovery procedure.
- **Mandatory initramfs hook pairing:** the target `/etc/mkinitcpio.conf` (or
  active drop-in) must use `systemd` + `sd-encrypt` for LUKS2, for example:
  `HOOKS=(base systemd autodetect microcode modconf kms keyboard sd-vconsole block sd-encrypt filesystems fsck)`
  (add `plymouth` at the verified position for the selected kernel; final hook
  order must be tested in QEMU). **Never use `udev` + `sd-encrypt` together**
  and never mix the legacy `encrypt` hook with `systemd` hooks — that breaks
  boot-time LUKS unlock. Never retain the live `archiso`/`archiso_loop_mnt`
  hooks.
- Configure root unlock with the explicit kernel command line parameters
  `rd.luks.name=<UUID>=cryptroot root=/dev/mapper/cryptroot rootflags=subvol=@,compress=zstd:3,noatime rw`
  where `<UUID>` is the LUKS2 partition/container UUID. Unencrypted Btrfs root
  omits `rd.luks.name` but still requires
  `rootflags=subvol=@,compress=zstd:3,noatime`. An equivalent
  `/etc/crypttab.initramfs` approach is acceptable only after it is verified in
  QEMU; ensure `/etc/crypttab` covers any additional encrypted swap/volume.
- **GRUB + LUKS2 caveats:** the baseline keeps `/boot` on the ESP (UEFI) or a
  separate unencrypted ext4 partition (BIOS), so GRUB does not unlock the root
  filesystem; the initramfs unlocks it via `sd-encrypt`. If a future design
  asks GRUB itself to unlock LUKS2 (`GRUB_ENABLE_CRYPTODISK=y` or encrypted
  `/boot`), note that GRUB cryptomount support varies by build: many GRUB
  builds cannot unlock LUKS2 Argon2id (the `cryptsetup luksFormat` default)
  and require a PBKDF2 LUKS2 volume. Do not assume GRUB can unlock Argon2id
  LUKS2; verify in QEMU and either use PBKDF2-compatible LUKS2 for GRUB-unlocked
  volumes or keep `/boot` unencrypted. Encrypted `/boot` is not part of the
  Phase 2 baseline; if considered later it needs a separate ADR and QEMU tests.
- TPM2 auto-unlock is Phase 5 (opt-in, recovery key mandatory); do not claim
  it in Phase 2.

### 5.4 Bootloaders and snapshot rollback matrix

| Platform / choice | Bootloader | Kernel/initramfs location | Snapshot rollback support in Phase 2 |
|-------------------|------------|---------------------------|--------------------------------------|
| UEFI default | **systemd-boot** (`bootctl` from `systemd`) | ESP mounted `/boot`, loader entries under `/boot/loader/entries` | No boot-menu snapshot entries in Phase 2. Keep `linux` (and optionally `linux-lts`) entries; recover via live/rescue media + `snapper rollback` until snapshot boot integration is tested/implemented. |
| UEFI alternative | **GRUB** (`grub-install --target=x86_64-efi`) | `/boot` (ESP or separate ext4) | Unencrypted Btrfs: `grub-btrfs` boot-menu snapshot entries (must be verified in QEMU). LUKS2 + snapshot menu is **not claimed** until GRUB cryptomount + Btrfs snapshot boot is explicitly tested; default to `snapper rollback` recovery for encrypted installs. |
| BIOS | **GRUB** (`grub-install --target=i386-pc`) | Separate ext4 `/boot` | Same as GRUB UEFI: unencrypted Btrfs snapshot menu via `grub-btrfs`; encrypted snapshot boot is verified/claimed only after QEMU validation. |
| Any ext4 | selected bootloader | same | No snapshots; use normal backups. |

Bootloader implementation notes:

- **systemd-boot:** install to the ESP with `bootctl install` (or equivalent
  verified invocation), write `/boot/loader/loader.conf` and per-kernel loader
  entries with `root=`, `rootflags=subvol=@...`, LUKS unlock parameters as
  needed (`rd.luks.name=<UUID>=cryptroot` for LUKS2), `rw`, and `quiet splash`
  for Plymouth. Keep at least a fallback kernel entry (optional `linux-lts`
  selection) as a recovery path. Run `mkinitcpio -P` for every selected kernel.
- **GRUB:** write `/etc/default/grub` with `GRUB_CMDLINE_LINUX` and
  `GRUB_CMDLINE_LINUX_DEFAULT` (for LUKS2 + Btrfs include
  `rd.luks.name=<UUID>=cryptroot root=/dev/mapper/cryptroot
  rootflags=subvol=@...`), install to the correct target (`x86_64-efi` on UEFI
  with the ESP path; `i386-pc` on BIOS device), and run `grub-mkconfig -o
  /boot/grub/grub.cfg`.
  For Btrfs with `grub-btrfs`, install/enable its daemon only for the supported
  (unencrypted, tested) path and regenerate its config. Follow the GRUB +
  LUKS2 Argon2id/PBKDF2 caveat in section 5.3.
- **Snapshots:** on Btrfs, configure `snapper` config for `/` and
  `snap-pac`; verify a test package transaction produces pre/post snapshots.
  `snapper rollback <id>` followed by reboot is the universal recovery path;
  boot-menu snapshot selection is only promised on the verified GRUB path.
- **Initramfs:** always generated after cleanup/config changes using the target
  kernel(s) and selected root/encryption options. Never ship an initramfs built
  from the live `archiso` configuration on disk.

---

## 6. Post-Install Live-Cleanup and Fail-Closed Verification Specification

This is the highest-risk part of Phase 2. The live environment intentionally
contains passwordless sudo, a known live user/password, an ephemeral pacman
keyring, archiso initramfs hooks, and a live-only SDDM credential hint. None of
these may exist on an installed target.

### 6.1 Cleanup actions (implemented in Phase 2A `lithos_postinstall`)

Phase 2A implements these actions in
`installer/calamares/modules/lithos_installer/cleanup.py` and invokes the
verifier at the end; the Calamares job wrapper is
`modules/lithos_postinstall/main.py` and the standalone CLI is
`installer/calamares/lithos_postinstall.py`. For Offline installs (copying the
curated image), perform each removal and then let `lithos_verify` prove the
result. For Online installs, the same verifier runs even though the source
should already be clean.

- Remove `/etc/sudoers.d/lithos` (live `NOPASSWD: ALL`) and ensure installed
  users get standard password-prompting sudo (`%wheel ALL=(ALL:ALL) ALL` in
  `/etc/sudoers` or a password-required drop-in). Never add `NOPASSWD`.
- Delete the live `lithos` account and group from `/etc/passwd`, `/etc/shadow`,
  `/etc/group`, `/etc/gshadow`, and remove `/home/lithos`. Keep only the
  account(s) created by the user page and ensure the selected account is a
  member of `wheel` consistently in `/etc/group` and `/etc/gshadow` so
  password-required wheel sudo works with root-password setup disabled. The
  selected login name is validated with Calamares' `users` rules
  (`^[a-z_][a-z0-9_-]*\$?$`, max 31 characters), and reserved names (`root`,
  `nobody`, `lithos`) are rejected so the live account cannot be recreated.
  The upstream `removeuser` module runs globally and ignores a missing-user
  `userdel` failure; `lithos_postinstall` performs the authoritative cleanup
  and fails closed on any surviving `lithos` entry.
- Replace live password hashes: root must be locked (`!`) or explicitly set to
  a new installer-chosen password; never retain the live `lithos` password hash.
- Remove the live `pacman-init.service` and `etc-pacman.d-gnupg.mount` unit
  files and any `multi-user.target.wants/` enablement symlinks. Initialize a
  real on-disk `/etc/pacman.d/gnupg` keyring and populate Arch + Lithos keys so
  `pacman` works on first boot without a tmpfs keyring.
- Remove `/usr/share/sddm/themes/lithos/theme.conf.user`, write the target SDDM
  configuration (or `/etc/sddm.conf.d/` drop-in) selecting the Lithos theme with
  `showLiveHint=false`, and ensure there is no live-user autologin. The packaged
  theme must remain the source of shared theme assets.
- Remove `/etc/mkinitcpio.conf.d/archiso.conf` (and any live archiso drop-in),
  remove the `mkinitcpio-archiso` package cleanly in the target chroot with
  pacman (`pacman -Rns --noconfirm mkinitcpio-archiso`), and regenerate the
  target initramfs with `mkinitcpio -P` after writing installed-system hooks
  (including `systemd` + `sd-encrypt` for LUKS2, filesystem, and Plymouth as
  configured). No `archiso`/`archiso_loop_mnt` references may remain in target
  mkinitcpio configuration or package database, and every installed kernel must
  have a freshly generated initramfs.
- Enable `firewalld.service` cleanly in the target chroot with
  `systemctl enable firewalld.service` (creating the target systemd wants
  link) and apply the safe desktop zone configuration from section 7.4. In
  Offline mode the image/package payload must provide `firewalld`; missing
  firewall packages are an explicit installation failure, not a silent skip.
- Replace live identity/network state: hostname/hosts/locale/timezone/localtime
  from installer choices; remove live NetworkManager connection profiles/state
  and regenerate SSH host keys (or ensure no live host keys are copied); clear
  `/root` live shell history.
- Remove the copied `/etc/machine-id` (and `/var/lib/dbus/machine-id`), generate
  a fresh unique machine-id inside the target, and remove any copied
  `/var/lib/systemd/random-seed`.
- Write target `/etc/pacman.conf` with `SigLevel = Required DatabaseOptional`
  (and safe `LocalFileSigLevel = Optional`) and zero `TrustAll` directives in
  `/etc/pacman.conf` or `/etc/pacman.d/`; enable `[lithos]` only with real
  mirror entries from `lithos-mirrorlist` when Phase 1C hosting is live.
- Write target `/etc/fstab` and `/etc/crypttab` (when applicable), including the
  Btrfs subvolume mounts/options from section 5.2.

### 6.2 Verifier contract (implemented as `lithos_verify`)

Phase 2A implements the verifier in
`installer/calamares/modules/lithos_installer/verify.py` with the Calamares
wrapper `modules/lithos_verify/main.py` and standalone CLI
`installer/calamares/lithos_verify.py`. Offline unit tests cover passing targets
and each rejection case. The verifier runs against the mounted target root,
**not** the live root, and must treat "file missing" vs "check could not run"
as failures. It receives the target root path and the live ISO's machine-id
captured before copying (if applicable), checks every row below, and exits
nonzero on any failure or unexpected error. Calamares must abort installation on
nonzero exit.

| Check | Required assertion |
|-------|--------------------|
| No passwordless sudo | No active `NOPASSWD` directive in target `/etc/sudoers` or `/etc/sudoers.d/*` (in particular no `NOPASSWD: ALL`). Standard `%wheel ALL=(ALL:ALL) ALL` or equivalent password-required rule is present. |
| No live user | No `lithos` entry in target `/etc/passwd`, `/etc/shadow`, `/etc/group`, or `/etc/gshadow`; target `/home/lithos` does not exist. User-created account(s) exist and are valid. When a selected username is supplied (Calamares `globalstorage` `username` or CLI/module config `--username`/`username`), the exact selected account must exist once in both `/etc/passwd` and `/etc/shadow` with a login shell, active password hash, UID `1000..65533`, `/home/<name>` home directory, and a real non-symlink home directory; it must also be listed as a member of exactly one `wheel` entry in both `/etc/group` and `/etc/gshadow` with matching member lists. Reserved/invalid usernames fail closed. |
| No live root password | Target root shadow hash is locked (`!`/`*`) or was set by the installer to a new password; it does not equal the live ISO root hash. |
| No live pacman-init/tmpfs keyring | Target `/etc/systemd/system/pacman-init.service` and `/etc/systemd/system/etc-pacman.d-gnupg.mount` are absent; no unit enablement symlink for `pacman-init.service` exists; `pacman-init.service` is not enabled; target `/etc/pacman.d/gnupg` is a real initialized keyring directory (not a tmpfs mount unit). |
| No live SDDM overlay | Target `/usr/share/sddm/themes/lithos/theme.conf.user` is absent; no active `showLiveHint=true` in target SDDM config/theme; no live-user autologin. |
| No archiso hooks | No `archiso` or `archiso_loop_mnt` token in target `/etc/mkinitcpio.conf`, `/etc/mkinitcpio.conf.d/*`, or `/etc/mkinitcpio.d/*`; `mkinitcpio-archiso` is not installed in the target pacman database; target initramfs images exist and were generated by `mkinitcpio -P` for every installed kernel after cleanup. For LUKS2, hooks pair `systemd` with `sd-encrypt` (never `udev` + `sd-encrypt`) and boot entries carry `rd.luks.name=<UUID>=cryptroot`, `root=/dev/mapper/cryptroot`, and `rootflags=subvol=@`. |
| Valid unique machine-id | Target `/etc/machine-id` exists, is a single line matching `^[0-9a-f]{32}$`, is non-empty, is not all zeros, and differs from the live ISO machine-id (captured before copy). If `/var/lib/dbus/machine-id` exists, it matches the target machine-id. |
| Pacman verification policy | Active target `/etc/pacman.conf` has `SigLevel = Required DatabaseOptional` (verified via target config parsing / `pacman-conf` in chroot, not just comments); zero occurrences of `TrustAll` under `/etc/pacman.conf` and `/etc/pacman.d/`; remote repositories do not relax `SigLevel`. `[lithos]` uses the real mirrorlist once hosted, never an `Optional TrustAll` placeholder. |
| Target boot/storage config | `/etc/fstab` has valid target entries (including Btrfs subvolumes when selected); `/etc/crypttab` exists for additional encrypted volumes; selected bootloader config exists and references the target root/LUKS UUID correctly. |
| Live state cleanup | No copied live NetworkManager profiles, `/root` shell history, or `/home/lithos`; SSH host keys were regenerated/absent as appropriate. |
| Firewall state (installed system) | `firewalld` is installed; `systemctl enable firewalld.service` was run in the target chroot and the enablement symlink exists in target systemd wants; default zone configuration is the safe desktop baseline (no SSH service exposed unless user opted into SSH server). |

Implementation notes for the verifier:

- Do checks with explicit paths under `$TARGET_ROOT` (or `chroot "$TARGET_ROOT"
  ...` for tools such as `systemctl`, `pacman-conf`, `pacman -Q`, and
  `getent`), avoiding host `/etc` leakage. Use `grep`/`awk` on active
  non-comment directives rather than naive substring matches for sudoers and
  pacman config.
- Collect all failures, print a clear list with file paths, and return nonzero.
  This same check set must also run in automated QEMU install tests after
  first boot from the target disk.

---

## 7. Hardware-Aware and Post-Install Configuration

### 7.1 Kernel and microcode

- Default kernel: Arch `linux`; offer `linux-lts` as an optional fallback
  (recommended for recovery). Generate initramfs and boot entries for each
  installed kernel.
- Detect CPU vendor (`/proc/cpuinfo` / `lscpu`) and ensure the matching
  `intel-ucode` or `amd-ucode` package is installed. In Offline mode the image
  may contain both; do not fail because the other is present. In Online mode
  install the matching package.

### 7.2 GPU detection

- Detect GPU(s) via `lspci`/`/sys` class codes. Intel/AMD integrated GPUs use
  Mesa (`mesa` plus `vulkan-intel` / `vulkan-radeon` where appropriate).
- NVIDIA laptops/desktops: select the appropriate open/proprietary driver
  stack (`nvidia-open` for supported Turing+ GPUs, legacy `nvidia` otherwise)
  plus utils when available. Online mode may fetch these packages; Offline mode
  can only use what is on the ISO, so the UI must state when a GPU driver needs
  an Online install and must never silently fail over to an unusable driver
  configuration.
- Hybrid graphics/PRIME configuration and exact package sets are validated in
  Phase 4; Phase 2 records detected hardware and applies the baseline driver
  packages available in the chosen mode.

### 7.3 Virtual machines

- Detect hypervisor via `/sys/class/dmi/id/product_name` /
  `systemd-detect-virt`. Optionally install guest integration packages
  (`qemu-guest-agent`, VirtualBox guest additions, VMware tools, SPICE agent)
  only when online or present in the offline image; never hard-require them.
- Do not enable host-only services that break boot under QEMU/BIOS/UEFI tests.

### 7.4 `firewalld` (ADR-0011)

- On installed systems only, install `firewalld`, run
  `systemctl enable firewalld.service` inside the target chroot (never only on
  the live host), and apply a safe desktop default zone compatible with
  NetworkManager. The Offline ISO payload/package set must include `firewalld`
  (`iso/packages.x86_64.minimal` now lists it, though no ISO has been rebuilt
  with that package-list update yet); if unavailable, the install fails
  explicitly.
- Baseline: default `public` zone, allow outbound traffic and DHCP client
  leases; do not expose `ssh` or other inbound services unless the user enables
  an SSH server option (then allow `ssh` in the relevant zone). Use
  `firewall-offline-cmd` or drop-in zone XML in the target chroot so first boot
  starts with the intended rules. Verify the target enablement symlink and
  first-boot `firewall-cmd --state` = `running`. The live ISO does not have to
  run `firewalld`.
- Verify in QEMU that `firewall-cmd --state` is `running` on the installed
  system and that no unexpected inbound service is open by default.

### 7.5 Opt-in `paru` (ADR-0010)

- `paru` is **not installed by default**, never used during ISO builds, and
  never invoked implicitly by `lithpkg`.
- Online install offers an explicit, unchecked-by-default option to install
  `paru` from the signed `[lithos]` repository (built from a reviewed,
  pinned PKGBUILD; prerequisites such as `base-devel` and `git` selected
  explicitly). Offline install must only offer it if the offline image actually
  includes the signed package; otherwise show it as unavailable with an
  explanatory note.

### 7.6 Other installed defaults

- Configure and enable `sddm.service`, NetworkManager, Bluetooth (when
  applicable), `power-profiles-daemon`, `systemd-timesyncd`, `fstrim.timer`
  (for Btrfs/SSD), and `zram-generator` default swap.
- On Btrfs: enable/configure `snapper`, `snap-pac`, and (on the supported GRUB
  path) `grub-btrfsd`; verify a dummy/meta package transaction produces
  pre/post snapshots.
- Activate Plymouth with the `lithos` theme and rebuild initramfs; SDDM uses
  `lithos-sddm-theme` with `showLiveHint=false` and no live `theme.conf.user`.
- Do not enable unrelated Phase 3 tools/apps by default; keep the base desktop
  focused and package-managed from `[lithos]`.

---

## 8. Verification and Phase 2 Exit-Gate Test Matrix

Phase 2 is not complete until the following are executed and documented:

1. **Static/package checks:** `make check`, `make test-unit`, all new scripts
   in `shellcheck`, Python tests/ruff, JSON/YAML validation, PKGBUILD `.SRCINFO`
   freshness, `namcap` zero critical errors, clean-chroot builds of Calamares
   and installer-config packages.
2. **QEMU install matrix:**
   - UEFI + systemd-boot + Btrfs + LUKS2 (Offline and Online).
   - BIOS + GRUB + ext4 (Offline and Online).
   - UEFI + GRUB + Btrfs (unencrypted) with `grub-btrfs` snapshot menu and
     `snapper rollback` test.
   - Optional LUKS2 + ext4; confirm bootloader/encryption paths.
   - Online install with `paru` unchecked (default) and once with it explicitly
     checked, verifying `paru` absence/presence respectively.
3. **Target invariant checks:** run `lithos_verify` during install and repeat
   equivalent checks after first boot from the installed disk. Specifically
   assert section 6.2 items: no `NOPASSWD: ALL`, no live `lithos` user/account,
   no `pacman-init.service`/tmpfs keyring mount, no `theme.conf.user`/live SDDM
   hint, no archiso hooks, valid unique machine-id, `SigLevel = Required
   DatabaseOptional`, zero `TrustAll`.
4. **First-boot behavior:** branded Plymouth, branded SDDM with no live
   credentials hint, login as created user, password-required sudo, Plasma 6
   Wayland session, network working, `firewalld` active, `lithpkg doctor`
   healthy, `pacman -Syu` clean, and no live artifacts.
5. **Rolling upgrade + rollback:** after a package transaction, verify
   `snap-pac` snapshots on Btrfs; on supported GRUB path select a snapshot in
   the boot menu, boot it, run `snapper rollback`, and confirm recovery. On
   systemd-boot/LUKS2 paths verify the documented live/rescue `snapper rollback`
   procedure instead of claiming boot-menu snapshots.
6. **Offline isolation:** run an Offline install with networking disabled in
   QEMU and confirm it completes using only ISO contents.

---

## 9. Implementation Order and Open Questions

Suggested implementation order and current Phase 2A progress:

1. Finish Phase 1C signed repo/hosting/live-only split so packages installed by
   the ISO are authoritative. **Done** (PR #5, 2026-12-29; offline custody and
   manual visual checks remain tracked in `PHASE1C_CHECKLIST.md`).
2. Package Calamares (`packages/lithos-calamares/`) and installer config
   (`packages/lithos-calamares-config/`); add minimal `settings.conf` +
   `branding/lithos/` and verify Calamares launches in the live environment.
   **Phase 2B-1 package sources done:** `settings.conf`, `users.conf`,
   `removeuser.conf`, `branding/lithos/`, custom job wrappers, both PKGBUILDs,
   `.SRCINFO`, and package-layout tests are in-tree; Calamares availability was
   checked (absent from official Arch repos) and the pinned v3.3.14 build plan
   is recorded in [CALAMARES_PACKAGING.md](CALAMARES_PACKAGING.md).
   Clean-chroot build/sign/publish, ISO wiring, and live launch verification
   remain Phase 2B-2.
3. Implement `lithos_partition`, Btrfs layout, LUKS2, fstab/crypttab, and
   systemd-boot/GRUB setup; prove installs in QEMU BIOS/UEFI. **Partially
   done:** pure layout/fstab/crypttab/initramfs/cmdline generation, hooks and
   cleanup-side bootloader config writes are implemented and unit-tested;
   partitioning execution, bootloader binary installation, and QEMU install
   proof remain pending.
4. Implement Offline install from pristine SquashFS + cleanup + fail-closed
   verifier; never ship a path that can copy live credentials. **Partially
   done:** Offline/Online mode policy, selected-username cleanup/verification,
   and the fail-closed verifier are implemented and unit-tested against
   synthetic target trees; `iso/packages.x86_64.minimal` now lists `firewalld`,
   but SquashFS extraction, an ISO rebuild with the updated package list, and
   QEMU install tests remain pending.
5. Implement Online netinstall package groups + hardware module + `firewalld`
   + opt-in `paru`. **Partially done:** pure Online package-group/paru policy,
   `firewalld` zone XML, and enablement requirement are implemented and tested;
   network install execution, hardware detection, and GUI integration remain
   pending.
6. Add automated QEMU installer tests and update ROADMAP/AGENTS/SECURITY docs
   only after each gate actually passes. **Pending**; Phase 2A is unit/static
   verification only.

Open items to verify during implementation (do not assume):

- ~~Whether Calamares is packaged in the official Arch repositories at
  implementation time; if not, pin/build upstream in a clean chroot.~~
  Checked 2026-12-29: `calamares` is absent from the official Arch
  repositories; pinned v3.3.14 source/checksum/build plan and both package
  sources are documented in
  [CALAMARES_PACKAGING.md](CALAMARES_PACKAGING.md). Clean-chroot build,
  publication, and upstream `.asc` verification remain release gates.
- Exact Calamares module APIs across the pinned release (branding API,
  `unpackfs` SquashFS source path, netinstall group format, Python module
  entry points). The wrappers and configs were checked against the extracted
  v3.3.14 schemas, `module.desc` Python-job interface, and
  `libcalamares.utils.target_env_call` signatures; full live Calamares
  execution still requires the Phase 2B-2 ISO wiring and QEMU smoke test.
- GRUB + LUKS2 + Btrfs snapshot boot behavior (`grub-btrfs` and cryptomount);
  until tested, keep snapshot menu support limited to unencrypted Btrfs and use
  live/rescue `snapper rollback` for encrypted systems.
- Offline NVIDIA/GPU package availability and ISO size impact of any offline
  driver addition; communicate online-only requirements honestly.
- `firewalld` offline zone defaults with NetworkManager under installed-system
  first boot (package-list entry added; ISO rebuild and QEMU verification
  still pending).

---

## 10. Out of Scope for Phase 2

- Secure Boot signing/sbctl/UKI enrollment (Phase 5).
- TPM2 auto-unlock (Phase 5).
- Live USB persistence and Ventoy matrix (Phase 5).
- Automated snapshot boot integration for systemd-boot beyond fallback kernel
  entries (revisit after GRUB snapshot rollback is verified; Phase 3+).
- Full Welcome/Doctor/Assistant applications and advanced Phase 4 hardware
  tooling (separate phases).
