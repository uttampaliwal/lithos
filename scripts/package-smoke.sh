#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
#
# End-to-end local packaging smoke check (used by CI):
#   1. build every packages/*/PKGBUILD with scripts/repo-build.sh --local
#   2. sign packages and repository metadata with an ephemeral throwaway GPG
#      key generated inside a temporary GNUPGHOME (never committed or uploaded)
#   3. stage flat regular files with cp -L
#   4. run scripts/repo-publish-check.sh pinned to the ephemeral fingerprint
#
# This complements, but does not replace, real clean-chroot builds via
# extra-x86_64-build.

set -euo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
REPO_ROOT=$(cd -- "$SCRIPT_DIR/.." && pwd)

die() {
    printf 'ERROR: %s\n' "$*" >&2
    exit 1
}

info() {
    printf '==> %s\n' "$*"
}

usage() {
    cat <<'EOF'
Usage: scripts/package-smoke.sh [--skip PACKAGE ...]

Build every packages/*/PKGBUILD with scripts/repo-build.sh --local, sign the
resulting repository with a throwaway GPG key, stage regular files, and run
repo-publish-check.sh.

Options:
  --skip PACKAGE   Exclude one package directory from this smoke run and pass
                   the remaining package names explicitly to repo-build.sh.
                   This is intended for heavy C++ packages such as
                   lithos-calamares in the minimal CI container; the
                   authoritative dependency/build gate for those packages is
                   the clean-chroot build.
  -h, --help       Show this help.
EOF
}

SKIP_PACKAGES=()
while (($# > 0)); do
    case "$1" in
        --skip)
            (($# >= 2)) || die "--skip requires a package name"
            SKIP_PACKAGES+=("$2")
            shift 2
            ;;
        --skip=*)
            SKIP_PACKAGES+=("${1#--skip=}")
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            die "Unknown argument: $1 (use --help)"
            ;;
    esac
done

if [[ ${EUID} -eq 0 ]]; then
    die "Do not run package-smoke.sh as root; makepkg and repo-build.sh require a regular user"
fi

for tool in gpg gpgconf makepkg pacman repo-add tar awk; do
    command -v "$tool" >/dev/null 2>&1 || die "$tool not found"
done

shopt -s nullglob
all_pkgbuilds=("$REPO_ROOT"/packages/*/PKGBUILD)
shopt -u nullglob
((${#all_pkgbuilds[@]} > 0)) || die "No PKGBUILDs found under $REPO_ROOT/packages"

pkgbuilds=()
selected_packages=()
for pkgbuild in "${all_pkgbuilds[@]}"; do
    package_dir=$(dirname -- "$pkgbuild")
    package_name=$(basename -- "$package_dir")
    skipped=0
    for skipped_name in "${SKIP_PACKAGES[@]}"; do
        if [[ "$package_name" == "$skipped_name" ]]; then
            skipped=1
            break
        fi
    done
    if ((skipped)); then
        info "Skipping $package_name in this local smoke run (clean-chroot build remains authoritative)"
        continue
    fi
    pkgbuilds+=("$pkgbuild")
    selected_packages+=("$package_name")
done

for skipped_name in "${SKIP_PACKAGES[@]}"; do
    [[ -f "$REPO_ROOT/packages/$skipped_name/PKGBUILD" ]] ||
        die "--skip package not found: $skipped_name"
done
((${#pkgbuilds[@]} > 0)) || die "No packages selected for package-smoke.sh"

TMP_ROOT=$(mktemp -d "${TMPDIR:-/tmp}/lithos-package-smoke.XXXXXX")
GNUPGHOME="$TMP_ROOT/gnupg"

cleanup() {
    gpgconf --homedir "$GNUPGHOME" --kill gpg-agent >/dev/null 2>&1 || true
    rm -rf -- "$TMP_ROOT"
}
trap cleanup EXIT

mkdir -p -- "$TMP_ROOT/tmp"
install -d -m 0700 -- "$GNUPGHOME"
export GNUPGHOME
export TMPDIR="$TMP_ROOT/tmp"

KEY_UID="Lithos CI Package Smoke <ci-package-smoke@lithos.invalid>"
gpg --batch --pinentry-mode loopback --passphrase '' \
    --quick-generate-key "$KEY_UID" ed25519 sign 0

FINGERPRINT=$(
    gpg --batch --with-colons --list-keys "$KEY_UID" |
        awk -F: '$1 == "fpr" { print $10; exit }'
)
if [[ ! "$FINGERPRINT" =~ ^([0-9A-F]{40}|[0-9A-F]{64})$ ]]; then
    die "Failed to determine ephemeral GPG fingerprint (got: ${FINGERPRINT:-none})"
fi

REPO_DIR="$TMP_ROOT/repo/x86_64"
WORK_DIR="$TMP_ROOT/work"
STAGING_DIR="$TMP_ROOT/publish"

info "Building ${#pkgbuilds[@]} packages locally and signing with ephemeral key $FINGERPRINT"
LITHOS_GPG_KEY="$FINGERPRINT" \
LITHOS_REPO_WORK_DIR="$WORK_DIR" \
    "$REPO_ROOT/scripts/repo-build.sh" --local --repo-dir "$REPO_DIR" \
    "${selected_packages[@]}"

mkdir -p -- "$STAGING_DIR"
for metadata in lithos.db lithos.db.sig lithos.files lithos.files.sig; do
    [[ -e "$REPO_DIR/$metadata" ]] ||
        die "Missing $REPO_DIR/$metadata after repository build"
    cp -L -- "$REPO_DIR/$metadata" "$STAGING_DIR/$metadata"
done

shopt -s nullglob
package_assets=("$REPO_DIR"/*.pkg.tar.*)
shopt -u nullglob
((${#package_assets[@]} > 0)) || die "No package archives were produced in $REPO_DIR"
cp -L -- "${package_assets[@]}" "$STAGING_DIR/"

"$REPO_ROOT/scripts/repo-publish-check.sh" \
    --repo-dir "$STAGING_DIR" \
    --gpg-key "$FINGERPRINT"

info "Package smoke check passed for ${#pkgbuilds[@]} packages; ephemeral signing key was discarded"
