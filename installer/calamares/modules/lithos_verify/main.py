# SPDX-License-Identifier: GPL-3.0-only
"""Calamares job wrapper for the standalone ``lithos_verify`` checks."""

from __future__ import annotations

import sys
from pathlib import Path

_MODULE_FILE = Path(__file__).resolve()
_MODULES_DIR = _MODULE_FILE.parents[1]
_INSTALLED_CORE_DIR = _MODULE_FILE.parents[3] / "lithos-calamares"
for _candidate in (_MODULES_DIR, _INSTALLED_CORE_DIR):
    if (_candidate / "lithos_installer" / "__init__.py").is_file():
        if str(_candidate) not in sys.path:
            sys.path.insert(0, str(_candidate))
        break

from lithos_installer.accounts import normalize_selected_username
from lithos_installer.layout import (
    Bootloader,
    CrypttabEntry,
    Filesystem,
    Firmware,
    StorageLayout,
)
from lithos_installer.verify import VerifyOptions, verify_target

try:
    import libcalamares
except ImportError:  # pragma: no cover - only importable inside Calamares
    libcalamares = None  # type: ignore[assignment]


def pretty_name() -> str:
    return "Verifying installed Lithos target invariants"


def _configuration() -> dict:
    if libcalamares is None:
        return {}
    config = getattr(libcalamares.job, "configuration", None)
    return config if isinstance(config, dict) else {}


def _selected_username(config: dict) -> str | None:
    global_username = libcalamares.globalstorage.value("username")
    if global_username not in (None, ""):
        return normalize_selected_username(global_username)
    return normalize_selected_username(config.get("username"))


def _layout_from_config(config: dict) -> StorageLayout | None:
    raw = config.get("layout")
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise TypeError("layout must be a mapping")
    raw_entries = raw.get("crypttab_entries", [])
    if not isinstance(raw_entries, list):
        raise TypeError("crypttab_entries must be a list")
    entries = []
    for item in raw_entries:
        if not isinstance(item, dict):
            raise TypeError("crypttab_entries entries must be mappings")
        entries.append(
            CrypttabEntry(
                name=str(item["name"]),
                device=str(item["device"]),
                keyfile=str(item.get("keyfile", "none")),
                options=str(item.get("options", "luks")),
            )
        )
    return StorageLayout(
        filesystem=Filesystem(raw["filesystem"]),
        bootloader=Bootloader(raw["bootloader"]),
        firmware=Firmware(raw["firmware"]),
        boot_source=str(raw["boot_source"]),
        root_source=raw.get("root_source"),
        encrypted=bool(raw.get("encrypted", False)),
        luks_uuid=raw.get("luks_uuid"),
        crypttab_entries=tuple(entries),
    )


def run():
    if libcalamares is None:
        return ("libcalamares is unavailable", "Run inside Calamares")
    try:
        config = _configuration()
        root = libcalamares.globalstorage.value("rootMountPoint")
        if not root:
            return (
                "Lithos target verification failed",
                "Calamares global storage has no rootMountPoint",
            )
        report = verify_target(
            VerifyOptions(
                target_root=Path(root),
                live_machine_id=config.get("live_machine_id"),
                live_root_hash=config.get("live_root_hash"),
                layout=_layout_from_config(config),
                username=_selected_username(config),
                ssh_server=bool(config.get("ssh_server", False)),
                live_ssh_public_keys=tuple(
                    str(item) for item in config.get("live_ssh_public_keys", [])
                ),
            )
        )
    except Exception as exc:  # noqa: BLE001 - convert any failure into Calamares error
        return ("Lithos target verification failed", str(exc))
    if not report.ok:
        return ("Lithos target verification failed", report.format())
    return None
