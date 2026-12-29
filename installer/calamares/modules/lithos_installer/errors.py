# SPDX-License-Identifier: GPL-3.0-only
"""Shared exception types for the Phase 2A Lithos installer core."""

from __future__ import annotations


class InstallerError(Exception):
    """Base error for invalid installer input or an unsafe install plan."""


class PostinstallError(InstallerError):
    """Raised when post-install cleanup cannot prove a safe target."""


class TargetCommandError(PostinstallError):
    """Raised when a command executed inside the target chroot fails."""

    def __init__(self, message: str, *, returncode: int | None = None) -> None:
        super().__init__(message)
        self.returncode = returncode
