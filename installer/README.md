# Installer (Phase 2A foundation + Phase 2B-1 packages)

The live ISO still uses the stock `archinstall` launcher (`lithos-install`).
Phase 2A implements the testable installer foundation under
`installer/calamares/`; Phase 2B-1 adds the in-tree
`lithos-calamares` and `lithos-calamares-config` PKGBUILDs under `packages/`,
but does **not** wire Calamares into the live ISO yet. The packages still need
clean-chroot build/sign/publish validation, and Phase 2B-2 handles ISO package
lists, launcher/polkit integration, execution configs, and QEMU install tests.
The Phase 2 implementation contract is
[docs/INSTALLER_DESIGN.md](../docs/INSTALLER_DESIGN.md) and the pinned
Calamares packaging/status document is
[docs/CALAMARES_PACKAGING.md](../docs/CALAMARES_PACKAGING.md).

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
        ├── users.conf             # reserve `lithos`, password-required wheel sudo, no autologin
        ├── removeuser.conf        # remove the live `lithos` account before user creation
        ├── lithos_installer/      # pure, offline-testable core package
        │   ├── accounts.py        # Calamares-compatible selected-username validation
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
- **Selected username policy:** `settings.conf` runs `removeuser` (configured
  to remove the stale live `lithos` account) before `users`. Calamares v3.3.14
  only supports a global exec sequence, so `removeuser` runs in both Offline
  and Online installs; upstream `RemoveUserJob` treats an already-absent
  account as a logged warning and still returns success, so
  `lithos_postinstall`/`lithos_verify` provide the fail-closed live-account
  gate. `users.conf` reserves `lithos` alongside Calamares' always-forbidden
  `root`/`nobody`, keeps password-required `wheel` sudo, and disables
  root-password setup and autologin by default. The job wrappers read the
  chosen username from Calamares global storage (falling back to module config
  `username`) and pass it into cleanup/verification; names are validated with
  Calamares' `users` rules (`^[a-z_][a-z0-9_-]*\$?$`, max 31 characters).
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
  runtime state. When a selected username is supplied, it also requires the
  exact account in `/etc/passwd` and `/etc/shadow` with an active password, UID
  `1000..65533`, login shell, and real `/home/<name>` directory, plus a single
  `/etc/group` `wheel` entry whose member list matches `/etc/gshadow` and
  contains the selected username. This guarantees the selected account has
  password-required sudo while root-password setup is disabled. It works on a
  mounted target root and never assumes host `/`.

## Packaged layout (Phase 2B-1)

`packages/lithos-calamares-config` consumes this canonical tree through
package-local symlinks and installs:

- `settings.conf` → `/usr/share/calamares/settings.conf`
- `modules/users.conf` and `modules/removeuser.conf` →
  `/usr/share/calamares/modules/`
- `branding/lithos/branding.desc` →
  `/usr/share/calamares/branding/lithos/branding.desc`; the matching artwork
  path symlinks are packaged by `lithos-branding` to its canonical image files
- `modules/lithos_postinstall/` and `modules/lithos_verify/` →
  `/usr/lib/calamares/modules/`
- `modules/lithos_installer/` →
  `/usr/lib/lithos-calamares/lithos_installer/`
- the standalone CLIs → `/usr/lib/lithos-calamares/`, with
  `/usr/bin/lithos-postinstall` and `/usr/bin/lithos-verify` symlinks

The CLI and Calamares wrapper import bootstrap supports both this source tree
and the installed `/usr/lib/lithos-calamares` layout. The package has been
locally staged and its installed `--help` entry points tested, but the package
has not yet been clean-chroot built or published.

## Standalone usage

The CLIs run without Calamares (root is required only when chroot commands or
disk writes are actually performed). From a source checkout:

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

Use `--encrypted --luks-uuid <UUID>` for LUKS2, `--ssh-server` to allow
inbound SSH in the firewalld public zone, and `--username <name>` to require a
specific selected login account (reserved/invalid names fail closed). `--help`
lists all options.

## Phase 2B-1 scope and remaining work

Implemented in-tree:

- `packages/lithos-calamares` pins upstream Calamares v3.3.14 with verified
  source SHA-256, explicit dependency/build options, schema checks, and an
  honest unverified-`.asc` status.
- `packages/lithos-calamares-config` installs the canonical settings,
  branding, custom Python modules, pure core, and standalone CLIs using the
  paths listed above.
- Offline package-layout/import tests and CI package-smoke skip policy for the
  heavy C++ package.

Still pending before Phase 2B-2:

- Clean-chroot builds, archive `namcap`, signing, publication, and the
  independent UID-bearing upstream signature verification documented in
  [docs/CALAMARES_PACKAGING.md](../docs/CALAMARES_PACKAGING.md).
- Calamares GUI/partition/unpackfs/Online netinstall execution and
  `lithos-install` launcher wiring; `iso/` configuration and the live-only
  overlay remain untouched pending Phase 2B.
- Hardware detection, live user-creation execution, and QEMU installer smoke
  tests.
- Offline payload rebuild: `iso/packages.x86_64.minimal` now lists `firewalld`
  as required by ADR-0011, but no ISO has been rebuilt with it and the Offline
  payload gate remains unverified end-to-end until Phase 2B.

## Offline tests

Installer unit tests run without root or Calamares:

```bash
pytest -q tests/unit/test_installer_*.py
```

They cover mode/package policy, storage layout rendering, firewalld zone XML,
cleanup, every verifier rejection path, Calamares job wrappers with a fake
`libcalamares`, CLI behavior, and YAML parsing of the shipped configs.
