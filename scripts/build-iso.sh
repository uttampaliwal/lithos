#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
#
# Build the Lithos ISO with a disposable build-only pacman keyring that trusts
# the Arch Linux and Lithos public keys. The generated keyring and pacman.conf
# are removed after the build; no production signing key is required.
#
# Usage:
#   scripts/build-iso.sh [--work-dir DIR] [--out-dir DIR] [--profile DIR]
#
# Environment:
#   LITHOS_VARIANT        minimal (default) or full (read by iso/profiledef.sh)
#   LITHOS_KERNEL_PARAMS  Kernel command line (read by iso/profiledef.sh)

set -euo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)

WORK_DIR="/var/tmp/lithos-work"
OUT_DIR="out"
PROFILE_DIR="iso"

usage() {
    cat <<'EOF'
Usage: scripts/build-iso.sh [--work-dir DIR] [--out-dir DIR] [--profile DIR]

Build the Lithos ISO using mkarchiso and a disposable build-only pacman keyring
containing the Arch Linux and Lithos public keys.
EOF
}

die() {
    printf 'ERROR: %s\n' "$*" >&2
    exit 1
}

info() {
    printf '==> %s\n' "$*"
}

while (($# > 0)); do
    case "$1" in
        --work-dir)
            (($# >= 2)) || die "--work-dir requires a directory"
            WORK_DIR=$2
            shift 2
            ;;
        --out-dir)
            (($# >= 2)) || die "--out-dir requires a directory"
            OUT_DIR=$2
            shift 2
            ;;
        --profile)
            (($# >= 2)) || die "--profile requires a directory"
            PROFILE_DIR=$2
            shift 2
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            printf 'ERROR: unknown argument: %s\n' "$1" >&2
            usage >&2
            exit 2
            ;;
    esac
done

[[ -n "$WORK_DIR" ]] || die "WORK_DIR must not be empty"
[[ -n "$OUT_DIR" ]] || die "OUT_DIR must not be empty"
[[ -d "$PROFILE_DIR" ]] || die "Profile directory not found: $PROFILE_DIR"
[[ -f "$PROFILE_DIR/pacman.conf" ]] ||
    die "Profile pacman.conf not found: $PROFILE_DIR/pacman.conf"

for tool in mkarchiso pacman-key pacman-conf gpg gpgconf unshare awk; do
    command -v "$tool" >/dev/null 2>&1 || die "$tool not found"
done

if [[ -d "$WORK_DIR" ]]; then
    info "Cleaning previous work directory: $WORK_DIR"
    if [[ ${EUID} -eq 0 ]]; then
        rm -rf -- "$WORK_DIR"
    elif unshare --map-auto --map-root-user -- true 2>/dev/null; then
        unshare --map-auto --map-root-user -- rm -rf -- "$WORK_DIR"
    else
        rm -rf -- "$WORK_DIR"
    fi
fi
mkdir -p -- "$OUT_DIR"

BUILD_TMP=$(mktemp -d "${TMPDIR:-/tmp}/lithos-build.XXXXXX")
BUILD_KEYRING="$BUILD_TMP/gnupg"
BUILD_PACMAN_CONF="$BUILD_TMP/pacman.conf"

cleanup() {
    local status=$?
    trap - EXIT
    if [[ -n "${BUILD_KEYRING:-}" && -d "$BUILD_KEYRING" ]]; then
        gpgconf --homedir "$BUILD_KEYRING" --kill all >/dev/null 2>&1 || true
    fi
    if [[ -n "${BUILD_TMP:-}" && -d "$BUILD_TMP" ]]; then
        rm -rf -- "$BUILD_TMP"
    fi
    exit "$status"
}
trap cleanup EXIT

info "Work directory: $WORK_DIR"
info "Output directory: $OUT_DIR"
"$SCRIPT_DIR/prepare-build-keyring.sh" \
    "$PROFILE_DIR/pacman.conf" "$BUILD_KEYRING" "$BUILD_PACMAN_CONF"

info "Running mkarchiso"
mkarchiso -v -C "$BUILD_PACMAN_CONF" -w "$WORK_DIR" -o "$OUT_DIR" "$PROFILE_DIR"
