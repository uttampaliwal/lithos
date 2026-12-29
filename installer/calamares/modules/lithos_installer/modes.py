# SPDX-License-Identifier: GPL-3.0-only
"""Install modes, package selection, firewalld, and opt-in paru policy.

This module is pure Python (stdlib only) so it can be unit tested without a
running Calamares process, chroot, or network connection.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import Enum

from .errors import InstallerError


class InstallMode(str, Enum):
    """Supported installer modes."""

    OFFLINE = "offline"
    ONLINE = "online"


DEFAULT_INSTALL_MODE = InstallMode.OFFLINE

PARU_PACKAGE = "paru"

LITHOS_CORE_PACKAGES: tuple[str, ...] = (
    "lithos-branding",
    "lithos-skel",
    "lithos-desktop-kde",
    "lithos-sddm-theme",
    "lithos-plymouth-theme",
    "lithos-hooks",
    "lithos-mirrorlist",
    "lithos-keyring",
    "lithpkg",
)

#: The offline payload is the curated live SquashFS image. It must contain the
#: signed Lithos packages and firewalld; the installer fails explicitly if any
#: required item is missing instead of silently skipping firewall enablement.
OFFLINE_REQUIRED_PACKAGES: tuple[str, ...] = LITHOS_CORE_PACKAGES + ("firewalld",)

#: Default Online install package set (official Arch repositories + signed
#: [lithos]). paru is intentionally absent and is only added on explicit
#: opt-in (ADR-0010).
ONLINE_DEFAULT_PACKAGES: tuple[str, ...] = (
    "base",
    "linux",
    "linux-firmware",
    "mkinitcpio",
    "sudo",
    "networkmanager",
    "pipewire",
    "pipewire-pulse",
    "wireplumber",
    "plasma-meta",
    "sddm",
    "plymouth",
    "konsole",
    "dolphin",
    "firewalld",
    "zram-generator",
    "snapper",
    "snap-pac",
    "btrfs-progs",
    *LITHOS_CORE_PACKAGES,
)

#: Optional Online package groups. Every package name here must resolve from
#: official Arch repositories or the signed [lithos] repository; phase 2B adds
#: repository-availability checks to CI before these become selectable in the
#: GUI.
ONLINE_OPTIONAL_GROUPS: dict[str, tuple[str, ...]] = {
    "linux-lts": ("linux-lts",),
    "browser": ("firefox",),
    "development": ("base-devel", "git", "neovim"),
    "office": ("libreoffice-fresh",),
    "gaming": ("steam", "gamemode", "mangohud", "gamescope"),
    "fonts": ("noto-fonts", "noto-fonts-emoji", "ttf-dejavu"),
    "ssh-server": ("openssh",),
}

_PACKAGE_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9@._+-]*$")


def parse_install_mode(value: str | InstallMode | None) -> InstallMode:
    """Return an InstallMode, defaulting to Offline when value is None."""

    if value is None:
        return DEFAULT_INSTALL_MODE
    if isinstance(value, InstallMode):
        return value
    if not isinstance(value, str):
        raise TypeError(f"unsupported install mode: {value!r}")
    if not value.strip():
        raise ValueError("install mode may not be empty")
    normalized = value.strip().lower()
    if normalized == InstallMode.OFFLINE.value:
        return InstallMode.OFFLINE
    if normalized == InstallMode.ONLINE.value:
        return InstallMode.ONLINE
    raise ValueError(
        f"unsupported install mode {value!r}; expected 'offline' or 'online'"
    )


def _validate_package_names(names: Iterable[str]) -> tuple[str, ...]:
    validated: list[str] = []
    seen: set[str] = set()
    for name in names:
        if not isinstance(name, str) or not _PACKAGE_NAME_RE.fullmatch(name):
            raise InstallerError(f"invalid package name: {name!r}")
        if name not in seen:
            seen.add(name)
            validated.append(name)
    return tuple(validated)


def validate_offline_payload(packages: Iterable[str]) -> None:
    """Fail if the offline payload lacks required packages (notably firewalld)."""

    available = set(packages)
    missing = [pkg for pkg in OFFLINE_REQUIRED_PACKAGES if pkg not in available]
    if missing:
        missing_text = ", ".join(missing)
        raise InstallerError(
            "offline install payload is missing required packages: "
            f"{missing_text}; update the offline image/package set rather than "
            "skipping required configure steps"
        )


@dataclass(frozen=True)
class InstallPlan:
    """Result of resolving an Offline or Online installation request."""

    mode: InstallMode
    packages: tuple[str, ...]
    optional_groups: tuple[str, ...] = ()
    paru_enabled: bool = False
    network_required: bool = False
    offline_required: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "packages", _validate_package_names(self.packages))


def plan_install(
    mode: str | InstallMode | None = None,
    *,
    paru_opt_in: bool = False,
    optional_groups: Sequence[str] = (),
    offline_payload_packages: Iterable[str] | None = None,
) -> InstallPlan:
    """Resolve package selection for Offline (default) or Online installs.

    Offline is the default mode. ``paru`` is never selected unless
    ``paru_opt_in=True`` and, for Offline mode, the payload explicitly contains
    the signed ``paru`` package.
    """

    resolved_mode = parse_install_mode(mode)
    resolved_groups = tuple(optional_groups)

    if resolved_mode is InstallMode.OFFLINE:
        if resolved_groups:
            raise InstallerError(
                "optional package groups are only available in Online mode"
            )

        offline_selection: list[str] = []
        if offline_payload_packages is not None:
            available = set(offline_payload_packages)
            validate_offline_payload(available)
            if paru_opt_in:
                if PARU_PACKAGE not in available:
                    raise InstallerError(
                        "paru was requested for an offline install but the offline "
                        "payload does not include the signed paru package"
                    )
                offline_selection.append(PARU_PACKAGE)
        elif paru_opt_in:
            raise InstallerError(
                "cannot enable paru for an offline install without confirming it is "
                "present in the offline payload"
            )

        return InstallPlan(
            mode=resolved_mode,
            packages=tuple(offline_selection),
            optional_groups=(),
            paru_enabled=bool(paru_opt_in and PARU_PACKAGE in offline_selection),
            network_required=False,
            offline_required=OFFLINE_REQUIRED_PACKAGES,
        )

    for group in resolved_groups:
        if group not in ONLINE_OPTIONAL_GROUPS:
            known = ", ".join(sorted(ONLINE_OPTIONAL_GROUPS))
            raise InstallerError(
                f"unknown Online optional package group {group!r}; known groups: {known}"
            )

    selected: list[str] = list(ONLINE_DEFAULT_PACKAGES)
    for group in resolved_groups:
        selected.extend(ONLINE_OPTIONAL_GROUPS[group])
    if paru_opt_in:
        selected.append(PARU_PACKAGE)

    return InstallPlan(
        mode=resolved_mode,
        packages=_validate_package_names(selected),
        optional_groups=resolved_groups,
        paru_enabled=paru_opt_in,
        network_required=True,
        offline_required=(),
    )
