#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Standalone CLI for Lithos post-install cleanup/configuration."""

from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
for _candidate in (
    _HERE / "modules",
    _HERE,
    _HERE.parents[1] / "lib" / "lithos-calamares",
    Path("/usr/lib/lithos-calamares"),
):
    if (_candidate / "lithos_installer" / "__init__.py").is_file():
        if str(_candidate) not in sys.path:
            sys.path.insert(0, str(_candidate))
        break

from lithos_installer.cleanup import postinstall_main

if __name__ == "__main__":
    raise SystemExit(postinstall_main())
