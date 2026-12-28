#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
#
# Create a disposable pacman keyring containing the Arch Linux public keys and
# the public Lithos release key, then write a temporary pacman.conf whose
# GPGDir points at that keyring. Only public keys are installed; pacman-key
# generates an ephemeral local pacman master key inside the disposable
# directory to locally trust the imported public keys. No production signing
# key is read or required.
#
# Usage:
#   scripts/prepare-build-keyring.sh <base-pacman.conf> <keyring-dir> <output-pacman.conf>

set -euo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
REPO_ROOT=$(cd -- "$SCRIPT_DIR/.." && pwd)
LITHOS_KEYRING_DIR="$REPO_ROOT/packages/lithos-keyring"
ARCH_KEYRING_DIR="/usr/share/pacman/keyrings"

usage() {
    cat <<'EOF'
Usage: scripts/prepare-build-keyring.sh <base-pacman.conf> <keyring-dir> <output-pacman.conf>

Populate <keyring-dir> with the Arch Linux and Lithos public pacman keys using a
disposable local pacman master key, and write <output-pacman.conf> as a copy of
<base-pacman.conf> with GPGDir pointing at <keyring-dir>.
EOF
}

die() {
    printf 'ERROR: %s\n' "$*" >&2
    exit 1
}

info() {
    printf '==> %s\n' "$*"
}

if (($# == 1)) && [[ "$1" == "-h" || "$1" == "--help" ]]; then
    usage
    exit 0
fi
if (($# != 3)); then
    usage >&2
    exit 2
fi

BASE_CONF=$1
KEYRING_DIR=$2
OUTPUT_CONF=$3

[[ -f "$BASE_CONF" && -r "$BASE_CONF" ]] ||
    die "Base pacman.conf not found or not readable: $BASE_CONF"
[[ -f "$LITHOS_KEYRING_DIR/lithos.gpg" ]] ||
    die "Missing Lithos public key: $LITHOS_KEYRING_DIR/lithos.gpg"
[[ -f "$LITHOS_KEYRING_DIR/lithos-trusted" ]] ||
    die "Missing Lithos trusted file: $LITHOS_KEYRING_DIR/lithos-trusted"
[[ -d "$ARCH_KEYRING_DIR" && -f "$ARCH_KEYRING_DIR/archlinux.gpg" ]] ||
    die "Arch Linux keyring files are missing under $ARCH_KEYRING_DIR (install archlinux-keyring)"

for tool in pacman-key pacman-conf gpg unshare awk find; do
    command -v "$tool" >/dev/null 2>&1 || die "$tool not found"
done

if [[ -e "$KEYRING_DIR" ]]; then
    [[ -d "$KEYRING_DIR" ]] || die "Keyring path exists and is not a directory: $KEYRING_DIR"
    [[ -z "$(find "$KEYRING_DIR" -mindepth 1 -maxdepth 1 -print -quit)" ]] ||
        die "Keyring directory must be empty: $KEYRING_DIR"
else
    install -d -m 0700 -- "$KEYRING_DIR"
fi
chmod 0700 -- "$KEYRING_DIR"
KEYRING_DIR=$(cd -- "$KEYRING_DIR" && pwd -P)

run_privileged() {
    if [[ ${EUID} -eq 0 ]]; then
        "$@"
    elif unshare --map-auto --map-root-user -- true 2>/dev/null; then
        unshare --map-auto --map-root-user -- "$@"
    else
        die "Cannot populate the build-only keyring: unprivileged user namespaces are unavailable and the script is not running as root"
    fi
}

info "Initializing disposable build-only pacman keyring: $KEYRING_DIR"
run_privileged pacman-key --gpgdir "$KEYRING_DIR" --init
info "Trusting Arch Linux public keys"
run_privileged pacman-key --gpgdir "$KEYRING_DIR" \
    --populate-from "$ARCH_KEYRING_DIR" --populate archlinux
info "Trusting Lithos public release key"
run_privileged pacman-key --gpgdir "$KEYRING_DIR" \
    --populate-from "$LITHOS_KEYRING_DIR" --populate lithos

MASTER_FPR=$(awk -F: '!/^[[:space:]]*#/ && NF {print $1; exit}' \
    "$LITHOS_KEYRING_DIR/lithos-trusted")
[[ "$MASTER_FPR" =~ ^[0-9A-F]{40}$ ]] ||
    die "Could not read the pinned Lithos master fingerprint from $LITHOS_KEYRING_DIR/lithos-trusted"
if ! gpg --homedir "$KEYRING_DIR" --batch \
    --no-default-keyring --keyring "$KEYRING_DIR/pubring.gpg" \
    --list-keys "$MASTER_FPR" >/dev/null 2>&1; then
    die "Pinned Lithos key $MASTER_FPR is missing from the build keyring"
fi

OUTPUT_DIR=$(dirname -- "$OUTPUT_CONF")
[[ -d "$OUTPUT_DIR" ]] || die "Output directory does not exist: $OUTPUT_DIR"
TMP_CONF=$(mktemp "$OUTPUT_DIR/.pacman.conf.XXXXXX")
cleanup_tmp() {
    rm -f -- "$TMP_CONF"
}
trap cleanup_tmp EXIT

LITHOS_BUILD_GPGDIR="$KEYRING_DIR" awk '
    BEGIN { inserted = 0 }
    /^\[options\][[:space:]]*$/ && !inserted {
        print
        print "GPGDir = " ENVIRON["LITHOS_BUILD_GPGDIR"]
        inserted = 1
        next
    }
    /^[[:space:]]*GPGDir[[:space:]]*=/ { next }
    { print }
    END { if (!inserted) exit 1 }
' "$BASE_CONF" >"$TMP_CONF" ||
    die "Base pacman.conf has no [options] section: $BASE_CONF"

if grep -Eq '^[[:space:]]*SigLevel[[:space:]]*=.*(TrustAll|Never)' "$TMP_CONF"; then
    die "Refusing weakened SigLevel in generated build pacman.conf"
fi
if ! grep -Eq '^\[lithos\][[:space:]]*$' "$TMP_CONF"; then
    die "Base pacman.conf does not define the [lithos] repository"
fi

GENERATED_GPGDIR=$(pacman-conf --config "$TMP_CONF" GPGDir | sed 's:/*$::')
[[ "$GENERATED_GPGDIR" == "$KEYRING_DIR" ]] ||
    die "Generated pacman.conf resolves GPGDir to '$GENERATED_GPGDIR', expected '$KEYRING_DIR'"

mv -f -- "$TMP_CONF" "$OUTPUT_CONF"
trap - EXIT
info "Wrote build-only pacman configuration: $OUTPUT_CONF"
