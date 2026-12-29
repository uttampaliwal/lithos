# SPDX-License-Identifier: GPL-3.0-only
"""Offline tests for install modes, package selection, and opt-in paru policy."""

from __future__ import annotations

import pytest
from lithos_installer.errors import InstallerError
from lithos_installer.modes import (
    DEFAULT_INSTALL_MODE,
    LITHOS_CORE_PACKAGES,
    OFFLINE_REQUIRED_PACKAGES,
    PARU_PACKAGE,
    InstallMode,
    parse_install_mode,
    plan_install,
    validate_offline_payload,
)


def _offline_payload(*, include_paru: bool = False) -> list[str]:
    packages = list(OFFLINE_REQUIRED_PACKAGES)
    if include_paru:
        packages.append(PARU_PACKAGE)
    return packages


def test_default_mode_is_offline():
    assert DEFAULT_INSTALL_MODE is InstallMode.OFFLINE
    assert parse_install_mode(None) is InstallMode.OFFLINE


@pytest.mark.parametrize("value", ["offline", "OFFLINE", " Offline "])
def test_parse_offline_mode(value):
    assert parse_install_mode(value) is InstallMode.OFFLINE


@pytest.mark.parametrize("value", ["online", "ONLINE", " Online "])
def test_parse_online_mode(value):
    assert parse_install_mode(value) is InstallMode.ONLINE


def test_parse_mode_accepts_enum():
    assert parse_install_mode(InstallMode.OFFLINE) is InstallMode.OFFLINE
    assert parse_install_mode(InstallMode.ONLINE) is InstallMode.ONLINE


@pytest.mark.parametrize("value", ["", "   "])
def test_parse_mode_rejects_empty(value):
    with pytest.raises(ValueError, match="may not be empty"):
        parse_install_mode(value)


def test_parse_mode_rejects_unknown():
    with pytest.raises(ValueError, match="unsupported install mode"):
        parse_install_mode("network")


@pytest.mark.parametrize("value", [42, True, b"offline", ["offline"]])
def test_parse_mode_rejects_non_string(value):
    with pytest.raises(TypeError, match="unsupported install mode"):
        parse_install_mode(value)  # type: ignore[arg-type]


def test_offline_plan_is_default_and_network_free():
    plan = plan_install()
    assert plan.mode is InstallMode.OFFLINE
    assert plan.packages == ()
    assert plan.network_required is False
    assert plan.offline_required == OFFLINE_REQUIRED_PACKAGES
    assert plan.paru_enabled is False


def test_offline_plan_with_validated_payload():
    payload = _offline_payload()
    plan = plan_install(offline_payload_packages=payload)
    assert plan.mode is InstallMode.OFFLINE
    assert plan.packages == ()
    assert plan.paru_enabled is False
    assert plan.network_required is False


@pytest.mark.parametrize("missing", list(OFFLINE_REQUIRED_PACKAGES))
def test_validate_offline_payload_rejects_each_required_package(missing):
    packages = [pkg for pkg in _offline_payload() if pkg != missing]
    with pytest.raises(InstallerError, match=missing):
        validate_offline_payload(packages)


def test_offline_plan_requires_firewalld_in_payload():
    payload = [pkg for pkg in _offline_payload() if pkg != "firewalld"]
    with pytest.raises(InstallerError, match="firewalld"):
        plan_install(offline_payload_packages=payload)


def test_offline_plan_rejects_optional_groups():
    with pytest.raises(InstallerError, match="only available in Online mode"):
        plan_install(
            "offline",
            optional_groups=("browser",),
            offline_payload_packages=_offline_payload(),
        )


def test_offline_paru_requires_payload_confirmation():
    with pytest.raises(InstallerError, match="without confirming"):
        plan_install("offline", paru_opt_in=True)


def test_offline_paru_rejected_when_absent_from_payload():
    with pytest.raises(InstallerError, match="does not include the signed paru"):
        plan_install(
            "offline",
            paru_opt_in=True,
            offline_payload_packages=_offline_payload(),
        )


def test_offline_paru_only_with_payload_opt_in():
    plan = plan_install(
        "offline",
        paru_opt_in=True,
        offline_payload_packages=_offline_payload(include_paru=True),
    )
    assert plan.paru_enabled is True
    assert plan.packages == (PARU_PACKAGE,)
    assert plan.network_required is False


def test_online_default_plan_includes_core_but_not_paru():
    plan = plan_install("online")
    assert plan.mode is InstallMode.ONLINE
    assert plan.network_required is True
    assert plan.paru_enabled is False
    assert PARU_PACKAGE not in plan.packages
    assert "firewalld" in plan.packages
    for package in LITHOS_CORE_PACKAGES:
        assert package in plan.packages
    assert plan.optional_groups == ()
    assert plan.offline_required == ()


def test_online_paru_is_explicit_opt_in():
    plan = plan_install("online", paru_opt_in=True)
    assert plan.paru_enabled is True
    assert plan.packages.count(PARU_PACKAGE) == 1


def test_online_optional_groups_are_added():
    plan = plan_install("online", optional_groups=("linux-lts", "ssh-server"))
    assert plan.optional_groups == ("linux-lts", "ssh-server")
    assert "linux-lts" in plan.packages
    assert "openssh" in plan.packages
    assert len(plan.packages) == len(set(plan.packages))


def test_online_unknown_optional_group_rejected():
    with pytest.raises(InstallerError, match="unknown Online optional package group"):
        plan_install("online", optional_groups=("does-not-exist",))


@pytest.mark.parametrize(
    "bad_name",
    ["", "Bad Name", "pkg;rm", "-rf", "pkg\nname", "UPPER"],
)
def test_install_plan_rejects_invalid_package_names(bad_name):
    from lithos_installer.modes import InstallPlan

    with pytest.raises(InstallerError, match="invalid package name"):
        InstallPlan(mode=InstallMode.OFFLINE, packages=(bad_name,))
