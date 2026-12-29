# Installer (Phase 2A foundation)

The live ISO still uses the stock `archinstall` launcher (`lithos-install`).
Phase 2A implements the testable installer foundation under
`installer/calamares/`; it does **not** package Calamares or wire the installer
into the live ISO yet. The Phase 2 implementation contract is
[docs/INSTALLER_DESIGN.md](../docs/INSTALLER_DESIGN.md) and the pinned
Calamares packaging plan is [docs/CALAMARES_PACKAGING.md](../docs/CALAMARES_PACKAGING.md).

## What is implemented (Phase 2A)

```text
installer/
├── README.md
└── calamares/
    ├── settings.conf              # Calamares module sequence (scaffolding)
    ├── branding/lithos/           # Riven Crest Calamares branding descriptor
    ├── lithos_postinstall.py      # standalone cleanup/config/verify CLI
    ├── lithos_verify.py           # standalone target verifier CLI
    └── modules/
        ├── lithos_installer/      # pure, offline-testable core package
        │   ├── modes.py           # Offline default / Online policy, firewalld, opt-in paru
        │   ├── layout.py          # Btrfs/ext4, LUKS2, fstab/crypttab/initramfs/cmdline
        │   ├── firewall.py        # safe firewalld public-zone XML
        │   ├── cleanup.py         # fail-closed post-install cleanup/configuration
        │   └── verify.py          # fail-closed target invariant verifier + CLI
        ├── lithos_postinstall/    # Calamares Python job wrapper
        └── lithos_verify/         # Calamares Python job wrapper
```

- **Modes and package policy:** Offline is the default and requires the
  curated payload to include the nine `[lithos]` packages plus `firewalld`
  (fails explicitly when missing). Online defines the default package set and
  optional groups. `paru` is never selected unless explicitly opted in.
- **Storage layout:** Btrfs uses sibling subvolumes `@`, `@home`, `@log`,
  `@pkg`, `@snapshots` with `compress=zstd:3,noatime`; ext4 is supported;
  optional LUKS2 uses `/dev/mapper/cryptroot` and requires `systemd` +
  `sd-encrypt` (never `udev` + `sd-encrypt`). It renders `/etc/fstab`,
  `/etc/crypttab`, `/etc/mkinitcpio.conf`, and the bootloader kernel cmdline.
- **Fail-closed cleanup (`lithos_postinstall`):** removes live sudoers, live
  `lithos` account/group/home, live root hash, live SDDM overlay/hint, live
  `pacman-init`/tmpfs keyring units, archiso hooks, live NetworkManager/SSH/
  random-seed/shell-history state, regenerates machine-id and target configs,
  enables `firewalld.service`, rebuilds initramfs, refreshes the selected
  bootloader config, and finally runs `lithos_verify`.
- **Fail-closed verifier (`lithos_verify`):** rejects `NOPASSWD` sudo, live
  `lithos` accounts or live root hash, `pacman-init.service` /
  `etc-pacman.d-gnupg.mount`, `theme.conf.user` or active live SDDM hint,
  archiso hooks and `mkinitcpio-archiso`, missing/duplicate/invalid/live
  machine-id, missing `SigLevel = Required DatabaseOptional` or any
  `TrustAll`, `udev` + `sd-encrypt` pairing, LUKS2 missing `systemd` +
  `sd-encrypt` or boot cmdline parameters, invalid `/etc/fstab` or
  `/etc/crypttab`, missing/disabled `firewalld` enablement, and remaining live
  runtime state. It works on a mounted target root and never assumes host `/`.

## Standalone usage

The CLIs run without Calamares (root is required only when chroot commands or
disk writes are actually performed):

```bash
# Run fail-closed cleanup, configuration, chroot commands, and verification
python3 installer/calamares/lithos_postinstall.py \
  --target /mnt/lithos-target \
  --filesystem btrfs --bootloader systemd-boot --firmware uefi \
  --boot-source UUID=... --root-source UUID=...

# Verify an already-configured target (nonzero exit on any failure)
python3 installer/calamares/lithos_verify.py \
  --target /mnt/lithos-target \
  --filesystem btrfs --bootloader systemd-boot --firmware uefi \
  --boot-source UUID=... --root-source UUID=...
```

Use `--encrypted --luks-uuid <UUID>` for LUKS2 and `--ssh-server` to allow
inbound SSH in the firewalld public zone. `--help` lists all options.

## Phase 2A scope and remaining work

Not yet implemented in this phase:

- `packages/lithos-calamares` and `packages/lithos-calamares-config` packaging
  and clean-chroot builds; see
  [docs/CALAMARES_PACKAGING.md](../docs/CALAMARES_PACKAGING.md).
- Calamares GUI/partition/unpackfs/Online netinstall execution and
  `lithos-install` launcher wiring; `iso/` is intentionally unchanged.
- Hardware detection, user-creation UI, and QEMU installer smoke tests.
- Offline payload update: `iso/packages.x86_64.minimal` does not install
  `firewalld` yet, so the Offline payload gate will fail explicitly until
  Phase 2B adds it (as required by ADR-0011).

## Offline tests

Installer unit tests run without root or Calamares:

```bash
pytest -q tests/unit/test_installer_*.py
```

They cover mode/package policy, storage layout rendering, firewalld zone XML,
cleanup, every verifier rejection path, Calamares job wrappers with a fake
`libcalamares`, CLI behavior, and YAML parsing of the shipped configs.
