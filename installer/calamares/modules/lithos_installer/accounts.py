# SPDX-License-Identifier: GPL-3.0-only
"""Account-name validation shared by cleanup, verification, and wrappers.

Calamares' ``users`` module creates the selected login account with ``useradd``
using the login rules below. The live ISO login name ``lithos`` is reserved so
an installed target can never retain or recreate the live account name.
"""

from __future__ import annotations

import re

from .errors import InstallerError

USERNAME_RE = re.compile(r"^[a-z_][a-z0-9_-]*\$?$")
MAX_USERNAME_LENGTH = 31
RESERVED_USERNAMES = frozenset({"root", "nobody", "lithos"})


def validate_username(value: str) -> str:
    """Validate a selected login name using Calamares' ``users`` rules."""

    if not isinstance(value, str) or not value:
        raise InstallerError(f"invalid username: {value!r}")
    if len(value) > MAX_USERNAME_LENGTH:
        raise InstallerError(
            f"invalid username {value!r}: maximum length is {MAX_USERNAME_LENGTH}"
        )
    if value in RESERVED_USERNAMES:
        raise InstallerError(f"invalid username {value!r}: reserved account name")
    if not USERNAME_RE.fullmatch(value):
        raise InstallerError(
            f"invalid username {value!r}: must match {USERNAME_RE.pattern}"
        )
    return value


def normalize_selected_username(value: object) -> str | None:
    """Return a validated selected username, treating empty/absent as unknown."""

    if value is None:
        return None
    if not isinstance(value, str):
        raise InstallerError("username must be a string")
    if value == "":
        return None
    return validate_username(value)
