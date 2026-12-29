# SPDX-License-Identifier: GPL-3.0-only
"""Offline tests for safe firewalld desktop zone defaults (ADR-0011)."""

from __future__ import annotations

import pytest
from lithos_installer.firewall import render_public_zone_xml, validate_public_zone_xml


def test_default_zone_is_safe_desktop_baseline():
    xml = render_public_zone_xml()
    assert "dhcpv6-client" in xml
    assert "ssh" not in xml
    assert validate_public_zone_xml(xml) == []


def test_ssh_zone_opt_in():
    xml = render_public_zone_xml(allow_ssh=True)
    assert 'name="ssh"' in xml
    assert validate_public_zone_xml(xml, allow_ssh=True) == []
    failures = validate_public_zone_xml(xml, allow_ssh=False)
    assert any("exposes unexpected inbound service" in item for item in failures)


def test_ssh_server_requires_ssh_rule():
    xml = render_public_zone_xml(allow_ssh=False)
    failures = validate_public_zone_xml(xml, allow_ssh=True)
    assert any("does not allow ssh" in item for item in failures)


@pytest.mark.parametrize(
    "xml",
    [
        "",
        "<zone>",
        "<notzone/>",
        "<zone><service/></zone>",
        '<zone><service name="http"/></zone>',
        '<zone><service name="ssh"/></zone>',
        '<zone><port port="22" protocol="tcp"/></zone>',
        '<zone><source address="0.0.0.0/0"/></zone>',
        '<zone><rule family="ipv4"/></zone>',
        "<zone><forward/></zone>",
        "<zone><masquerade/></zone>",
    ],
)
def test_invalid_or_unsafe_zone_configs_rejected(xml):
    failures = validate_public_zone_xml(xml)
    assert failures


def test_namespaced_zone_xml_is_supported():
    xml = (
        '<zone xmlns="http://firewalld.org/2018/schema/zone">'
        '<service name="dhcpv6-client"/></zone>'
    )
    assert validate_public_zone_xml(xml) == []
