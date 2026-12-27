#!/usr/bin/env bash
# Thin compatibility wrapper; the host setup implementation lives in
# scripts/setup-host.sh.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec "$SCRIPT_DIR/scripts/setup-host.sh" "$@"
