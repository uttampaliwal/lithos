# SPDX-License-Identifier: GPL-3.0-only
"""Calamares job wrapper for Lithos post-install cleanup and configuration."""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

# Calamares executes this file with its own working directory; import the
# pure core package explicitly. In the source tree it is a sibling under
# modules/; the lithos-calamares-config package installs it below
# /usr/lib/lithos-calamares.
_MODULE_FILE = Path(__file__).resolve()
_MODULES_DIR = _MODULE_FILE.parents[1]
_INSTALLED_CORE_DIR = _MODULE_FILE.parents[3] / "lithos-calamares"
for _candidate in (_MODULES_DIR, _INSTALLED_CORE_DIR):
    if (_candidate / "lithos_installer" / "__init__.py").is_file():
        if str(_candidate) not in sys.path:
            sys.path.insert(0, str(_candidate))
        break

from lithos_installer.accounts import normalize_selected_username
from lithos_installer.cleanup import PostinstallOptions, apply_postinstall
from lithos_installer.errors import InstallerError, TargetCommandError
from lithos_installer.layout import (
    Bootloader,
    CrypttabEntry,
    Filesystem,
    Firmware,
    StorageLayout,
)
from lithos_installer.modes import parse_install_mode

try:
    import libcalamares
except ImportError:  # pragma: no cover - only importable inside Calamares
    libcalamares = None  # type: ignore[assignment]


class CalamaresTargetRunner:
    """Run target commands through Calamares' target-environment helper.

    This reuses Calamares' target mounts/environment instead of invoking a
    bare ``chroot`` separately; it is a no-op in standalone unit tests.
    """

    def __init__(self, calamares_module: object) -> None:
        self._calamares = calamares_module

    def run(
        self, args: Sequence[str], *, check: bool = True
    ) -> subprocess.CompletedProcess[str]:
        utils = self._calamares.utils  # type: ignore[attr-defined]
        target_env_call = utils.target_env_call
        command = [str(arg) for arg in args]
        returncode = int(target_env_call(command))
        if check and returncode != 0:
            raise TargetCommandError(
                f"target command failed ({returncode}): {' '.join(command)}",
                returncode=returncode,
            )
        return subprocess.CompletedProcess(command, returncode, "", "")


def pretty_name() -> str:
    return "Cleaning and configuring the installed Lithos target"


def _configuration() -> dict:
    if libcalamares is None:
        return {}
    config = getattr(libcalamares.job, "configuration", None)
    return config if isinstance(config, dict) else {}


def _root_mount_point() -> Path:
    if libcalamares is None:
        raise InstallerError("libcalamares is not available")
    root = libcalamares.globalstorage.value("rootMountPoint")
    if not root:
        raise InstallerError("Calamares global storage has no rootMountPoint")
    return Path(root)


def _selected_username(config: dict) -> str | None:
    global_username = libcalamares.globalstorage.value("username")
    if global_username not in (None, ""):
        return normalize_selected_username(global_username)
    return normalize_selected_username(config.get("username"))


def _layout_from_config(config: dict) -> StorageLayout:
    raw_layout = config.get("layout")
    if not isinstance(raw_layout, dict):
        raise InstallerError("lithos_postinstall.conf must define a layout mapping")
    raw_entries = raw_layout.get("crypttab_entries", [])
    if not isinstance(raw_entries, list):
        raise InstallerError("crypttab_entries must be a list")
    entries = []
    for raw in raw_entries:
        if not isinstance(raw, dict):
            raise InstallerError("crypttab_entries entries must be mappings")
        entries.append(
            CrypttabEntry(
                name=str(raw["name"]),
                device=str(raw["device"]),
                keyfile=str(raw.get("keyfile", "none")),
                options=str(raw.get("options", "luks")),
            )
        )
    return StorageLayout(
        filesystem=Filesystem(raw_layout["filesystem"]),
        bootloader=Bootloader(raw_layout["bootloader"]),
        firmware=Firmware(raw_layout["firmware"]),
        boot_source=str(raw_layout["boot_source"]),
        root_source=raw_layout.get("root_source"),
        encrypted=bool(raw_layout.get("encrypted", False)),
        luks_uuid=raw_layout.get("luks_uuid"),
        crypttab_entries=tuple(entries),
    )


def run():
    if libcalamares is None:
        return ("libcalamares is unavailable", "Run inside Calamares")
    try:
        config = _configuration()
        target = _root_mount_point()
        layout = _layout_from_config(config)
        options = PostinstallOptions(
            target_root=target,
            layout=layout,
            mode=parse_install_mode(config.get("mode")),
            hostname=str(config.get("hostname", "lithos")),
            timezone=str(config.get("timezone", "UTC")),
            locale=str(config.get("locale", "en_US.UTF-8")),
            keymap=str(config.get("keymap", "us")),
            live_machine_id=config.get("live_machine_id"),
            machine_id=config.get("machine_id"),
            live_root_hash=config.get("live_root_hash"),
            root_password_hash=config.get("root_password_hash"),
            username=_selected_username(config),
            ssh_server=bool(config.get("ssh_server", False)),
            live_ssh_public_keys=tuple(
                str(item) for item in config.get("live_ssh_public_keys", [])
            ),
        )
        apply_postinstall(options, CalamaresTargetRunner(libcalamares))
    except Exception as exc:  # noqa: BLE001 - convert any failure into Calamares error
        return ("Lithos post-install cleanup failed", str(exc))
    return None
