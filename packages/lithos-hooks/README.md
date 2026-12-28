# lithos-hooks

Minimal first-party pacman hooks for Lithos installed systems. The package
deliberately does **not** reimplement hooks already owned by upstream Arch
packages:

- kernel/initramfs rebuilds are handled by `mkinitcpio`'s
  `60-mkinitcpio-remove.hook` and `90-mkinitcpio-install.hook`
- Btrfs snapshots are handled by `snap-pac`'s pre/post hooks
- `grub-btrfs` owns its snapshot-menu daemon; GRUB itself does not need a
  rebuild hook because Arch kernel/initramfs paths are stable
- `lithos-branding` owns the `os-release` refresh hook

## Hooks

| Installed hook | Trigger | Behavior |
|----------------|---------|----------|
| `/usr/share/libalpm/hooks/80-lithos-plymouth-theme.hook` + `/usr/share/libalpm/scripts/lithos-plymouth-theme` | install or upgrade of `lithos-plymouth-theme` | Selects the `lithos` Plymouth theme when `/etc/plymouth/plymouthd.conf` has no explicit theme, or refreshes it when `Theme=lithos`. An explicit different user theme (for example `Theme=bgrt`) is left untouched. Runs at priority 80 (before upstream `90-mkinitcpio-install.hook`) and only writes the theme selection with `plymouth-set-default-theme lithos` (no `-R`), so it never triggers a duplicate initramfs rebuild. `lithos-plymouth-theme` ships a trigger-only `/usr/lib/initcpio/install/lithos-plymouth-theme` file whose `build()`/`help()` are harmless no-ops; it must never be added to `HOOKS=`, and its `usr/lib/initcpio/*` path match makes upstream `90-mkinitcpio-install.hook` rebuild the initramfs once after this hook selects the theme. |
| `/usr/share/libalpm/hooks/95-lithos-systemd-boot.hook` + `/usr/share/libalpm/scripts/lithos-systemd-boot` | upgrade of `systemd` | Runs `bootctl --variables=no --graceful update` only when the reported ESP path is an actual mounted ESP and `<esp>/EFI/systemd/systemd-bootx64.efi` already exists. It never installs a bootloader, modifies EFI variables, or fails a transaction (always exit 0): missing/unmounted ESPs (chroot, container, `mkarchiso`) and an absent `systemd-bootx64.efi` are silent no-ops, while a failed `bootctl update` on a real mounted ESP prints a brief warning to stderr before continuing. |

The scripts are no-ops when their optional tools (`plymouth-set-default-theme`,
`bootctl`) are absent. They never write live-only credentials, sudoers,
`theme.conf.user`, or archiso hooks.

## Local validation

```bash
make check
make test-unit
scripts/repo-build.sh --local lithos-hooks
namcap packages/lithos-hooks/*.pkg.tar.*
scripts/package-smoke.sh
```

Clean-chroot builds use dependency-ordered `extra-x86_64-build -- -I ...`
dependency injection (see `scripts/repo-build.sh --dry-run` and
[docs/PHASE1C_CHECKLIST.md](../../docs/PHASE1C_CHECKLIST.md)); real
`extra-x86_64-build` execution still requires a host with working sudo/devtools
chroot access. Local `makepkg --nodeps` builds validate packaging and scripts
without modifying the host.
