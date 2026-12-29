# SPDX-License-Identifier: GPL-3.0-only
"""Safe firewalld desktop defaults generated for installed Lithos systems.

ADR-0011 requires installed systems to run ``firewalld`` with the public zone
as a safe desktop baseline: outbound traffic and DHCP client leases are allowed,
but inbound SSH is not exposed unless the user explicitly opts into an SSH
server. The live ISO does not need to run firewalld.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET

ALLOWED_BASELINE_SERVICES = frozenset({"dhcpv6-client"})
SSH_SERVICE = "ssh"


def render_public_zone_xml(*, allow_ssh: bool = False) -> str:
    """Render the target ``/etc/firewalld/zones/public.xml`` file."""

    services = ["dhcpv6-client"]
    if allow_ssh:
        services.append(SSH_SERVICE)

    lines = [
        '<?xml version="1.0" encoding="utf-8"?>',
        "<zone>",
        "  <short>Public</short>",
        "  <description>Lithos safe desktop baseline</description>",
    ]
    lines.extend(f'  <service name="{service}"/>' for service in services)
    lines.append("</zone>")
    return "\n".join(lines) + "\n"


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def validate_public_zone_xml(content: str, *, allow_ssh: bool = False) -> list[str]:
    """Validate a firewalld public zone against the safe desktop baseline."""

    failures: list[str] = []
    try:
        root = ET.fromstring(content)
    except ET.ParseError as exc:
        return [f"invalid firewalld public zone XML: {exc}"]

    if _local_name(root.tag) != "zone":
        failures.append(
            f"firewalld public zone root element is {root.tag!r}, expected 'zone'"
        )

    services: set[str] = set()
    for element in root.iter():
        name = _local_name(element.tag)
        if name == "service":
            service = element.attrib.get("name")
            if not service:
                failures.append("firewalld zone <service> entry lacks a name")
            else:
                services.add(service)
        elif name in {"port", "source", "rule", "forward", "masquerade"}:
            failures.append(
                f"firewalld public zone contains unsupported baseline entry <{name}>"
            )

    allowed = set(ALLOWED_BASELINE_SERVICES)
    if allow_ssh:
        allowed.add(SSH_SERVICE)
    unexpected = sorted(services - allowed)
    if unexpected:
        failures.append(
            "firewalld public zone exposes unexpected inbound service(s): "
            + ", ".join(unexpected)
        )
    if allow_ssh and SSH_SERVICE not in services:
        failures.append(
            "SSH server was enabled but firewalld public zone does not allow ssh"
        )
    return failures
