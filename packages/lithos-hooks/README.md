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
| `/usr/share/libalpm/hooks/95-lithos-plymouth-theme.hook` + `/usr/share/libalpm/scripts/lithos-plymouth-theme` | install or upgrade of `lithos-plymouth-theme` | Selects the `lithos` Plymouth theme when `/etc/plymouth/plymouthd.conf` has no explicit theme, or refreshes it when `Theme=lithos`. An explicit different user theme (for example `Theme=bgrt`) is left untouched. Uses `plymouth-set-default-theme -R lithos` to rebuild the initramfs only when `/etc/mkinitcpio.d/*.preset` and `mkinitcpio` exist; otherwise it calls `plymouth-set-default-theme lithos` without rebuilding. |
| `/usr/share/libalpm/hooks/95-lithos-systemd-boot.hook` + `/usr/share/libalpm/scripts/lithos-systemd-boot` | upgrade of `systemd` | Runs `bootctl --variables=no --graceful update` only when `<esp>/EFI/systemd/systemd-bootx64.efi` already exists. It never installs a bootloader or modifies EFI boot variables. |

The scripts are no-ops when their optional tools (`plymouth-set-default-theme`,
`bootctl`) are absent. They never write live-only credentials, sudoers,
`theme.conf.user`, or archiso hooks.

## Local validation

```bash
make check
make test-unit
scripts/repo-build.sh --local lithos-hooks
namcap packages/lithos-hooks/*.pkg.tar.*
```

Clean-chroot builds require devtools/sudo access and repo-aware local
`lithos-*` dependency support (see
[docs/PHASE1C_CHECKLIST.md](../../docs/PHASE1C_CHECKLIST.md)); local
`makepkg --nodeps` builds validate packaging and scripts without modifying the
host.
