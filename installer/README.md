# Installer (Phase 2 — design phase)

No Calamares configuration or custom modules are implemented yet; the live ISO
still uses the stock `archinstall` launcher (`lithos-install`).

The Phase 2 implementation contract — module pipeline, Offline/Online modes,
Btrfs/LUKS2 layouts, bootloader and snapshot-rollback matrix, `firewalld`,
opt-in `paru`, and the fail-closed post-install live-cleanup verification
checks — is defined in [docs/INSTALLER_DESIGN.md](../docs/INSTALLER_DESIGN.md).

Planned layout once implementation starts:

```text
installer/
├── calamares/
│   ├── settings.conf
│   ├── branding/lithos/
│   └── modules/
└── archinstall/
```
