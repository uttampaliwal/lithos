# SPDX-License-Identifier: GPL-3.0-only
"""Offline tests for selected Linux login-name validation."""

from __future__ import annotations

import pytest
from installer_test_support import make_options
from lithos_installer.accounts import (
    MAX_USERNAME_LENGTH,
    RESERVED_USERNAMES,
    normalize_selected_username,
    validate_username,
)
from lithos_installer.errors import InstallerError
from lithos_installer.verify import VerifyOptions


@pytest.mark.parametrize(
    "name",
    [
        "a",
        "_service",
        "alice",
        "user-name",
        "user_1",
        "samba$",
        "a" * MAX_USERNAME_LENGTH,
    ],
)
def test_validate_username_accepts_calamares_login_names(name):
    assert validate_username(name) == name


@pytest.mark.parametrize(
    "name",
    [
        "",
        " ",
        "Alice",
        "1alice",
        "-alice",
        "$alice",
        "alice$extra",
        "alice name",
        "alice\nroot",
        "alice:root",
        "a" * (MAX_USERNAME_LENGTH + 1),
    ],
)
def test_validate_username_rejects_invalid_login_names(name):
    with pytest.raises(InstallerError, match="invalid username"):
        validate_username(name)


@pytest.mark.parametrize("name", sorted(RESERVED_USERNAMES))
def test_validate_username_rejects_reserved_names(name):
    with pytest.raises(InstallerError, match="reserved account name"):
        validate_username(name)


@pytest.mark.parametrize("value", [None, 42, b"alice", ["alice"], True])
def test_validate_username_rejects_non_strings(value):
    with pytest.raises(InstallerError, match="invalid username"):
        validate_username(value)  # type: ignore[arg-type]


def test_normalize_selected_username_allows_absent_values():
    assert normalize_selected_username(None) is None
    assert normalize_selected_username("") is None
    assert normalize_selected_username("alice") == "alice"


@pytest.mark.parametrize("value", [42, b"alice", ["alice"]])
def test_normalize_selected_username_rejects_non_strings(value):
    with pytest.raises(InstallerError, match="username must be a string"):
        normalize_selected_username(value)


def test_options_reject_reserved_live_username(tmp_path):
    with pytest.raises(InstallerError, match="reserved account name"):
        make_options(tmp_path, username="lithos")
    with pytest.raises(InstallerError, match="reserved account name"):
        VerifyOptions(target_root=tmp_path, username="lithos")


@pytest.mark.parametrize("value", ["Alice", "1alice", "a" * 32, "alice bob"])
def test_options_reject_invalid_selected_username(tmp_path, value):
    with pytest.raises(InstallerError, match="invalid username"):
        make_options(tmp_path, username=value)
    with pytest.raises(InstallerError, match="invalid username"):
        VerifyOptions(target_root=tmp_path, username=value)


@pytest.mark.parametrize("value", [42, b"alice", ["alice"], True])
def test_options_reject_non_string_selected_username(tmp_path, value):
    with pytest.raises(InstallerError, match="username must be a string"):
        make_options(tmp_path, username=value)
    with pytest.raises(InstallerError, match="username must be a string"):
        VerifyOptions(target_root=tmp_path, username=value)
