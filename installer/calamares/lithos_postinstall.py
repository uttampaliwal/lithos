#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Standalone CLI for Lithos post-install cleanup/configuration."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "modules"))

from lithos_installer.cleanup import postinstall_main

if __name__ == "__main__":
    raise SystemExit(postinstall_main())
