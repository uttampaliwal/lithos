# SPDX-License-Identifier: GPL-3.0-only
"""Storage layouts, bootloader constraints, and generated target config files.

The Phase 2A core is pure Python so the layout rules from
``docs/INSTALLER_DESIGN.md`` can be tested offline without mounting disks.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from enum import Enum

from .errors import InstallerError

UUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)

_DEVICE_SOURCE_RE = re.compile(
    r"^(/dev/[A-Za-z0-9_./:+-]+|"
    r"(UUID|PARTUUID|LABEL|PARTLABEL)=[A-Za-z0-9_.:+-]+)$"
)


class Filesystem(str, Enum):
    """Supported target root filesystems."""

    BTRFS = "btrfs"
    EXT4 = "ext4"


class Bootloader(str, Enum):
    """Supported bootloaders."""

    SYSTEMD_BOOT = "systemd-boot"
    GRUB = "grub"


class Firmware(str, Enum):
    """Firmware platform used to select valid bootloader defaults."""

    UEFI = "uefi"
    BIOS = "bios"


BTRFS_SUBVOLUMES: tuple[tuple[str, str], ...] = (
    ("@", "/"),
    ("@home", "/home"),
    ("@log", "/var/log"),
    ("@pkg", "/var/cache/pacman/pkg"),
    ("@snapshots", "/.snapshots"),
)

BTRFS_COMPRESSION = "compress=zstd:3"
BTRFS_ATIME = "noatime"
BTRFS_MOUNT_OPTIONS = f"{BTRFS_COMPRESSION},{BTRFS_ATIME}"
BTRFS_SUBVOLUME_PATHS = dict(BTRFS_SUBVOLUMES)


def btrfs_mount_options(subvolume: str) -> str:
    """Return the canonical mount options for a Btrfs subvolume."""

    return f"subvol={subvolume},{BTRFS_MOUNT_OPTIONS}"


def is_valid_device_source(source: str) -> bool:
    """Return whether *source* looks like an fstab/kernel-cmdline device."""

    if not isinstance(source, str) or not _DEVICE_SOURCE_RE.fullmatch(source):
        return False
    if source.startswith("/dev/"):
        # Reject traversal and empty path components even though the character
        # class allows dots and slashes.
        parts = source.split("/")[1:]
        if any(part in {"", ".", ".."} for part in parts):
            return False
    return True


def normalize_uuid(value: str) -> str:
    """Validate and return a canonical lowercase UUID string."""

    if not isinstance(value, str) or not UUID_RE.fullmatch(value.strip()):
        raise InstallerError(f"invalid LUKS2 UUID: {value!r}")
    return value.strip().lower()


@dataclass(frozen=True)
class MountEntry:
    """One active ``/etc/fstab`` entry."""

    source: str
    target: str
    fstype: str
    options: str
    dump: int = 0
    passno: int = 0

    def render(self) -> str:
        return (
            f"{self.source}\t{self.target}\t{self.fstype}\t"
            f"{self.options}\t{self.dump}\t{self.passno}"
        )


@dataclass(frozen=True)
class CrypttabEntry:
    """One active ``/etc/crypttab`` entry."""

    name: str
    device: str
    keyfile: str = "none"
    options: str = "luks"

    def render(self) -> str:
        return f"{self.name}\t{self.device}\t{self.keyfile}\t{self.options}"


@dataclass(frozen=True)
class StorageLayout:
    """Validated storage, firmware, and bootloader selection.

    Btrfs uses the ADR-0004 subvolume layout; LUKS2 always maps the root
    partition to ``/dev/mapper/cryptroot`` and unlocks it with
    ``rd.luks.name=<UUID>=cryptroot`` plus ``systemd`` + ``sd-encrypt``.
    """

    filesystem: Filesystem
    bootloader: Bootloader
    firmware: Firmware
    boot_source: str
    root_source: str | None = None
    encrypted: bool = False
    luks_uuid: str | None = None
    crypttab_entries: tuple[CrypttabEntry, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        filesystem = Filesystem(self.filesystem)
        bootloader = Bootloader(self.bootloader)
        firmware = Firmware(self.firmware)
        object.__setattr__(self, "filesystem", filesystem)
        object.__setattr__(self, "bootloader", bootloader)
        object.__setattr__(self, "firmware", firmware)

        if not isinstance(self.boot_source, str) or not is_valid_device_source(
            self.boot_source
        ):
            raise InstallerError(
                f"invalid boot device source: {self.boot_source!r}; expected a "
                "/dev/... path or UUID=/PARTUUID= value"
            )

        if firmware is Firmware.BIOS and bootloader is Bootloader.SYSTEMD_BOOT:
            raise InstallerError(
                "systemd-boot requires UEFI firmware; use GRUB for BIOS installs"
            )

        if self.encrypted:
            if self.luks_uuid is None:
                raise InstallerError("LUKS2 encryption requires a luks_uuid")
            uuid = normalize_uuid(self.luks_uuid)
            object.__setattr__(self, "luks_uuid", uuid)
            if self.root_source is None:
                object.__setattr__(self, "root_source", "/dev/mapper/cryptroot")
            elif self.root_source != "/dev/mapper/cryptroot":
                raise InstallerError(
                    "encrypted root_source must be /dev/mapper/cryptroot "
                    f"(got {self.root_source!r})"
                )
        else:
            if self.luks_uuid is not None:
                raise InstallerError("luks_uuid is only valid when encrypted=True")
            if self.root_source is None:
                raise InstallerError(
                    "unencrypted installs require an explicit root_source"
                )
            if self.root_source == "/dev/mapper/cryptroot":
                raise InstallerError(
                    "unencrypted installs cannot use /dev/mapper/cryptroot"
                )
            if not is_valid_device_source(self.root_source):
                raise InstallerError(
                    f"invalid root device source: {self.root_source!r}"
                )

        entries = tuple(self.crypttab_entries)
        for entry in entries:
            if not isinstance(entry, CrypttabEntry):
                raise InstallerError(
                    f"crypttab_entries must contain CrypttabEntry, got {entry!r}"
                )
        validate_crypttab_entries(entries)
        object.__setattr__(self, "crypttab_entries", entries)

    @property
    def boot_fstype(self) -> str:
        return "vfat" if self.firmware is Firmware.UEFI else "ext4"

    def mount_entries(self) -> tuple[MountEntry, ...]:
        """Return the canonical fstab mount entries for this layout."""

        entries: list[MountEntry] = []
        if self.filesystem is Filesystem.BTRFS:
            assert self.root_source is not None
            for subvolume, mountpoint in BTRFS_SUBVOLUMES:
                entries.append(
                    MountEntry(
                        source=self.root_source,
                        target=mountpoint,
                        fstype="btrfs",
                        options=btrfs_mount_options(subvolume),
                    )
                )
        else:
            assert self.root_source is not None
            entries.append(
                MountEntry(
                    source=self.root_source,
                    target="/",
                    fstype="ext4",
                    options="defaults,noatime",
                    passno=1,
                )
            )

        boot_options = (
            "umask=0077" if self.firmware is Firmware.UEFI else ("defaults,noatime")
        )
        entries.append(
            MountEntry(
                source=self.boot_source,
                target="/boot",
                fstype=self.boot_fstype,
                options=boot_options,
                passno=2,
            )
        )
        return tuple(entries)

    def render_fstab(self) -> str:
        lines = [
            "# /etc/fstab - generated by the Lithos installer",
            "# <file system>\t<mount point>\t<type>\t<options>\t<dump>\t<pass>",
        ]
        lines.extend(entry.render() for entry in self.mount_entries())
        return "\n".join(lines) + "\n"

    def render_crypttab(self) -> str:
        lines = [
            "# /etc/crypttab - generated by the Lithos installer",
            "# <name>\t<device>\t<keyfile>\t<options>",
        ]
        if self.encrypted:
            lines.append(
                "# The root LUKS2 container cryptroot is unlocked by the initramfs "
                "via rd.luks.name on the kernel command line."
            )
        lines.extend(entry.render() for entry in self.crypttab_entries)
        return "\n".join(lines) + "\n"

    def mkinitcpio_hooks(self) -> tuple[str, ...]:
        """Return installed-system hooks; encrypt uses systemd + sd-encrypt."""

        hooks = [
            "base",
            "systemd",
            "autodetect",
            "microcode",
            "modconf",
            "kms",
            "keyboard",
            "sd-vconsole",
            "plymouth",
            "block",
        ]
        if self.encrypted:
            hooks.append("sd-encrypt")
        hooks.extend(("filesystems", "fsck"))
        return tuple(hooks)

    def render_mkinitcpio_conf(self) -> str:
        hooks = " ".join(self.mkinitcpio_hooks())
        return (
            "# /etc/mkinitcpio.conf - generated by the Lithos installer\n"
            "MODULES=()\n"
            "BINARIES=()\n"
            "FILES=()\n"
            f"HOOKS=({hooks})\n"
            'COMPRESSION="zstd"\n'
        )

    def kernel_cmdline(self) -> str:
        """Return the kernel command line for the target bootloader."""

        tokens: list[str] = []
        if self.encrypted:
            assert self.luks_uuid is not None
            tokens.append(f"rd.luks.name={self.luks_uuid}=cryptroot")
        tokens.append(f"root={self.root_source}")
        if self.filesystem is Filesystem.BTRFS:
            tokens.append(f"rootflags={btrfs_mount_options('@')}")
        tokens.extend(("rw", "quiet", "splash"))
        return " ".join(tokens)


def validate_crypttab_entries(entries: Iterable[CrypttabEntry]) -> None:
    """Reject duplicate or malformed additional crypttab entries."""

    seen: set[str] = set()
    for entry in entries:
        if entry.name in seen:
            raise InstallerError(f"duplicate crypttab mapping name: {entry.name!r}")
        seen.add(entry.name)
        if not entry.name or not re.fullmatch(r"[A-Za-z0-9_.-]+", entry.name):
            raise InstallerError(f"invalid crypttab mapping name: {entry.name!r}")
        if not is_valid_device_source(entry.device):
            raise InstallerError(f"invalid crypttab device: {entry.device!r}")
        if not entry.keyfile:
            raise InstallerError(f"invalid crypttab keyfile: {entry.keyfile!r}")
        if not entry.options:
            raise InstallerError(f"invalid crypttab options: {entry.options!r}")
