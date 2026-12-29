# SPDX-License-Identifier: GPL-3.0-only
"""Offline tests for storage layouts, Btrfs subvolumes, LUKS2, and boot configs."""

from __future__ import annotations

import pytest
from lithos_installer.errors import InstallerError
from lithos_installer.layout import (
    BTRFS_SUBVOLUMES,
    Bootloader,
    CrypttabEntry,
    Filesystem,
    Firmware,
    MountEntry,
    StorageLayout,
    btrfs_mount_options,
    is_valid_device_source,
    normalize_uuid,
    validate_crypttab_entries,
)

ROOT_SOURCE = "UUID=11111111-1111-1111-1111-111111111111"
BOOT_SOURCE = "UUID=22222222-2222-2222-2222-222222222222"
LUKS_UUID = "AAAAAAAA-BBBB-CCCC-DDDD-EEEEEEEEEEEE"


def _layout(**overrides):
    values = {
        "filesystem": Filesystem.BTRFS,
        "bootloader": Bootloader.SYSTEMD_BOOT,
        "firmware": Firmware.UEFI,
        "boot_source": BOOT_SOURCE,
        "root_source": ROOT_SOURCE,
    }
    if overrides.get("encrypted") and "root_source" not in overrides:
        values["root_source"] = None
    values.update(overrides)
    return StorageLayout(**values)


def test_btrfs_subvolume_catalog_matches_design():
    assert BTRFS_SUBVOLUMES == (
        ("@", "/"),
        ("@home", "/home"),
        ("@log", "/var/log"),
        ("@pkg", "/var/cache/pacman/pkg"),
        ("@snapshots", "/.snapshots"),
    )
    assert btrfs_mount_options("@home") == ("subvol=@home,compress=zstd:3,noatime")


def test_btrfs_fstab_has_each_subvolume_and_boot_entry():
    layout = _layout()
    entries = layout.mount_entries()
    by_target = {entry.target: entry for entry in entries}
    assert set(by_target) == {
        "/",
        "/home",
        "/var/log",
        "/var/cache/pacman/pkg",
        "/.snapshots",
        "/boot",
    }
    for subvolume, mountpoint in BTRFS_SUBVOLUMES:
        entry = by_target[mountpoint]
        assert entry.source == ROOT_SOURCE
        assert entry.fstype == "btrfs"
        assert entry.options == f"subvol={subvolume},compress=zstd:3,noatime"
        assert entry.dump == 0
        assert entry.passno == 0
        assert "discard" not in entry.options
    boot = by_target["/boot"]
    assert boot.source == BOOT_SOURCE
    assert boot.fstype == "vfat"
    assert boot.options == "umask=0077"
    assert boot.passno == 2

    rendered = layout.render_fstab()
    assert "subvol=@,compress=zstd:3,noatime" in rendered
    assert "subvol=@snapshots,compress=zstd:3,noatime" in rendered


def test_bios_boot_entry_is_ext4():
    layout = _layout(
        bootloader=Bootloader.GRUB,
        firmware=Firmware.BIOS,
    )
    boot = next(entry for entry in layout.mount_entries() if entry.target == "/boot")
    assert boot.fstype == "ext4"
    assert boot.options == "defaults,noatime"


def test_ext4_root_fstab_has_no_subvolume_and_noatime():
    layout = _layout(filesystem=Filesystem.EXT4)
    entries = layout.mount_entries()
    root = next(entry for entry in entries if entry.target == "/")
    assert root.source == ROOT_SOURCE
    assert root.fstype == "ext4"
    assert root.options == "defaults,noatime"
    assert root.passno == 1
    assert "subvol=" not in layout.render_fstab()


def test_kernel_cmdline_btrfs_and_ext4():
    btrfs = _layout().kernel_cmdline()
    assert f"root={ROOT_SOURCE}" in btrfs
    assert "rootflags=subvol=@,compress=zstd:3,noatime" in btrfs
    assert "rw" in btrfs
    assert "quiet splash" in btrfs
    assert "rd.luks.name" not in btrfs

    ext4 = _layout(filesystem=Filesystem.EXT4).kernel_cmdline()
    assert f"root={ROOT_SOURCE}" in ext4
    assert "rootflags=" not in ext4


def test_encrypted_layout_defaults_to_cryptroot_and_sd_encrypt():
    layout = _layout(
        encrypted=True,
        luks_uuid=LUKS_UUID,
        root_source=None,
    )
    assert layout.root_source == "/dev/mapper/cryptroot"
    assert layout.luks_uuid == LUKS_UUID.lower()
    cmdline = layout.kernel_cmdline()
    assert f"rd.luks.name={LUKS_UUID.lower()}=cryptroot" in cmdline
    assert "root=/dev/mapper/cryptroot" in cmdline
    assert "rootflags=subvol=@,compress=zstd:3,noatime" in cmdline
    hooks = layout.mkinitcpio_hooks()
    assert "systemd" in hooks
    assert "sd-encrypt" in hooks
    assert "udev" not in hooks
    assert "encrypt" not in hooks
    assert "archiso" not in hooks
    assert "archiso_loop_mnt" not in hooks
    conf = layout.render_mkinitcpio_conf()
    assert "HOOKS=(" in conf
    assert "systemd" in conf
    assert "sd-encrypt" in conf
    assert "archiso" not in conf


def test_unencrypted_hooks_never_contain_sd_encrypt():
    hooks = _layout().mkinitcpio_hooks()
    assert "systemd" in hooks
    assert "sd-encrypt" not in hooks
    assert "udev" not in hooks
    assert "archiso" not in hooks


@pytest.mark.parametrize(
    "overrides",
    [
        {"encrypted": True, "root_source": None},
        {
            "encrypted": True,
            "luks_uuid": LUKS_UUID,
            "root_source": ROOT_SOURCE,
        },
        {"encrypted": False, "root_source": None},
        {
            "encrypted": False,
            "root_source": "/dev/mapper/cryptroot",
        },
        {"encrypted": False, "luks_uuid": LUKS_UUID},
        {"encrypted": True, "luks_uuid": "not-a-uuid"},
        {"boot_source": "relative/path"},
        {"root_source": "not a device"},
        {"bootloader": Bootloader.SYSTEMD_BOOT, "firmware": Firmware.BIOS},
    ],
)
def test_invalid_layout_combinations_are_rejected(overrides):
    if "root_source" in overrides and overrides["root_source"] is None:
        overrides = {**overrides}
    with pytest.raises(InstallerError):
        _layout(**overrides)


def test_device_source_validation():
    for source in (
        "/dev/sda1",
        "/dev/disk/by-uuid/abc-123",
        "UUID=11111111-1111-1111-1111-111111111111",
        "PARTUUID=abc-123",
        "LABEL=lithos",
        "PARTLABEL=root",
    ):
        assert is_valid_device_source(source)
    for source in (
        "",
        "sda1",
        "UUID=",
        "UUID=bad source",
        "/dev/../etc/passwd",
        "http://example.com",
        "/dev/sda1\n",
    ):
        assert not is_valid_device_source(source)


def test_normalize_uuid_trims_and_lowercases():
    assert normalize_uuid(f"  {LUKS_UUID}  ") == LUKS_UUID.lower()
    with pytest.raises(InstallerError, match="invalid LUKS2 UUID"):
        normalize_uuid("nope")


def test_crypttab_entries_render_and_validate():
    entry = CrypttabEntry(
        name="cryptswap",
        device="UUID=33333333-3333-3333-3333-333333333333",
        keyfile="none",
        options="swap,cipher=aes-xts-plain64",
    )
    layout = _layout(encrypted=True, luks_uuid=LUKS_UUID, crypttab_entries=(entry,))
    rendered = layout.render_crypttab()
    assert "cryptswap" in rendered
    assert "UUID=33333333-3333-3333-3333-333333333333" in rendered
    assert "swap,cipher=aes-xts-plain64" in rendered


@pytest.mark.parametrize(
    "entries",
    [
        (
            CrypttabEntry("swap", ROOT_SOURCE),
            CrypttabEntry("swap", BOOT_SOURCE),
        ),
        (CrypttabEntry("bad name", ROOT_SOURCE),),
        (CrypttabEntry("name", "not a device"),),
        (CrypttabEntry("name", ROOT_SOURCE, keyfile=""),),
        (CrypttabEntry("name", ROOT_SOURCE, options=""),),
    ],
)
def test_invalid_crypttab_entries_rejected(entries):
    with pytest.raises(InstallerError):
        validate_crypttab_entries(entries)


def test_mount_entry_render_format():
    entry = MountEntry("UUID=x", "/", "btrfs", "subvol=@,noatime", 0, 0)
    assert entry.render() == "UUID=x\t/\tbtrfs\tsubvol=@,noatime\t0\t0"


def test_layout_normalizes_enum_strings():
    layout = StorageLayout(
        filesystem="btrfs",
        bootloader="grub",
        firmware="bios",
        boot_source=BOOT_SOURCE,
        root_source=ROOT_SOURCE,
    )
    assert layout.filesystem is Filesystem.BTRFS
    assert layout.bootloader is Bootloader.GRUB
    assert layout.firmware is Firmware.BIOS
