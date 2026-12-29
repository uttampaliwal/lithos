#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Standalone CLI for the Lithos target verifier."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "modules"))

from lithos_installer.verify import verify_main

if __name__ == "__main__":
    raise SystemExit(verify_main())
