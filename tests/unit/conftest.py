# SPDX-License-Identifier: GPL-3.0-only
"""Shared pytest configuration for offline unit tests."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CALAMARES_MODULES_DIR = REPO_ROOT / "installer" / "calamares" / "modules"

if str(CALAMARES_MODULES_DIR) not in sys.path:
    sys.path.insert(0, str(CALAMARES_MODULES_DIR))
