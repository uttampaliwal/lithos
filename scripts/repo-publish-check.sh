#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
#
# Preflight check for publishing [lithos] repository artifacts (ADR-0013).
#
# GitHub Releases:
#   - serves assets as flat filenames (no /$repo/os/$arch nesting)
#   - does not preserve symlinks
#   - requires every asset to be smaller than 2 GiB
#
# This script expects a publish-ready directory containing real files
# (for example a staging directory populated with `cp -L`), not the raw
# repo-add output with its `lithos.db -> lithos.db.tar.gz` symlinks.
# It verifies regular non-empty files, valid detached GPG signatures, the
# 2 GiB per-asset limit, and that the repository contains at least one package.

set -euo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
REPO_ROOT=$(cd -- "$SCRIPT_DIR/.." && pwd)

REPO_DIR="${LITHOS_REPO_DIR:-${REPO_DIR:-$REPO_ROOT/build/repo/x86_64}}"
MAX_ASSET_BYTES=$((2 * 1024 * 1024 * 1024))

usage() {
    cat <<'EOF'
Usage: scripts/repo-publish-check.sh [--repo-dir DIR]

Validate that a repository directory is safe to publish to GitHub Releases
(ADR-0013).

Required files in DIR:
  lithos.db, lithos.db.sig, lithos.files, lithos.files.sig
  at least one package archive (*.pkg.tar.*) and its matching *.sig

Every checked asset must be a regular, non-empty file (symlinks are rejected),
have a valid detached GPG signature, and be smaller than 2 GiB
(2147483648 bytes). Optional lithos.db.tar.* / lithos.files.tar.* archives
present in DIR are checked too.

The GPG public key used for signing must be present in the active keyring
(or GNUPGHOME).

Options:
  --repo-dir DIR   Directory to check (default: build/repo/x86_64)
  -h, --help       Show this help

Example:
  mkdir -p build/publish
  cp -L build/repo/x86_64/lithos.db build/repo/x86_64/lithos.db.sig \
        build/repo/x86_64/lithos.files build/repo/x86_64/lithos.files.sig \
        build/repo/x86_64/*.pkg.tar.* build/publish/
  scripts/repo-publish-check.sh --repo-dir build/publish

Note: copying `lithos.db.sig` etc. with `cp -L` yields flat regular files;
do not upload the raw repo-add symlinks.
EOF
}

die() {
    printf 'ERROR: %s\n' "$*" >&2
    exit 1
}

while (($# > 0)); do
    case "$1" in
        --repo-dir)
            (($# >= 2)) || die "--repo-dir requires a directory argument"
            REPO_DIR="$2"
            shift 2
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

[[ -d "$REPO_DIR" ]] || die "Repository directory not found: $REPO_DIR"
command -v gpg >/dev/null 2>&1 || die "gpg not found (install gnupg)"
REPO_DIR=$(cd -- "$REPO_DIR" && pwd)

error_count=0
asset_count=0
signature_count=0
declare -a publish_assets=()

fail() {
    printf 'ERROR: %s\n' "$*" >&2
    error_count=$((error_count + 1))
}

record_validated() {
    local kind=$1
    if [[ "$kind" == asset ]]; then
        asset_count=$((asset_count + 1))
    else
        signature_count=$((signature_count + 1))
    fi
}

validate_regular_file() {
    local path=$1
    local kind=$2
    local name=${path##*/}
    local kind_label="asset"
    [[ "$kind" == signature ]] && kind_label="signature"

    if [[ -L "$path" ]]; then
        fail "$name is a symlink; $kind_label files must be regular files (dereference with cp -L into a publish staging directory)"
        return 1
    fi
    if [[ ! -e "$path" ]]; then
        fail "$name is missing"
        return 1
    fi
    if [[ ! -f "$path" ]]; then
        fail "$name is not a regular file"
        return 1
    fi
    if [[ ! -s "$path" ]]; then
        fail "$name is empty"
        return 1
    fi

    local size
    size=$(stat -c '%s' -- "$path") || {
        fail "cannot determine size of $name"
        return 1
    }
    if (( size >= MAX_ASSET_BYTES )); then
        fail "$name is $size bytes; GitHub Releases assets must be smaller than 2 GiB ($MAX_ASSET_BYTES bytes; ADR-0013)"
        return 1
    fi

    record_validated "$kind"
    return 0
}

verify_signature() {
    local asset=$1
    local sig=$2
    local output

    if ! output=$(gpg --batch --verify "$sig" "$asset" 2>&1); then
        fail "invalid GPG signature for ${asset##*/} (${sig##*/})"
        while IFS= read -r line; do
            [[ -n "$line" ]] && printf '  %s\n' "$line" >&2
        done <<<"$output"
        return 1
    fi
    return 0
}

check_asset_and_signature() {
    local asset=$1
    local asset_ok=0
    local sig="${asset}.sig"

    if validate_regular_file "$asset" asset; then
        asset_ok=1
    fi

    if validate_regular_file "$sig" signature; then
        if ((asset_ok)); then
            verify_signature "$asset" "$sig" || true
        fi
    fi
}

# Required repository metadata aliases.
publish_assets+=(
    "$REPO_DIR/lithos.db"
    "$REPO_DIR/lithos.files"
)

# Optional underlying database archive names, if present in the directory.
shopt -s nullglob
for archive in "$REPO_DIR"/lithos.db.tar.* "$REPO_DIR"/lithos.files.tar.*; do
    case "$archive" in
        *.sig) continue ;;
        *.old) continue ;;
    esac
    publish_assets+=("$archive")
done

# Package archives.
package_count=0
for pkgfile in "$REPO_DIR"/*.pkg.tar.*; do
    case "$pkgfile" in
        *.sig) continue ;;
    esac
    publish_assets+=("$pkgfile")
    package_count=$((package_count + 1))
done
shopt -u nullglob

if ((package_count == 0)); then
    fail "no package archives (*.pkg.tar.*) found in $REPO_DIR"
fi

# Reject orphaned signatures that would be confusing or dangerous to publish.
shopt -s nullglob
for sig in "$REPO_DIR"/*.sig; do
    base=${sig%.sig}
    if [[ ! -e "$base" && ! -L "$base" ]]; then
        fail "orphan signature ${sig##*/} has no matching ${base##*/}"
    fi
done
shopt -u nullglob

printf '==> Checking repository publication readiness: %s\n' "$REPO_DIR"
for asset in "${publish_assets[@]}"; do
    check_asset_and_signature "$asset"
done

if ((error_count > 0)); then
    printf 'Repository publish check FAILED with %d error(s).\n' "$error_count" >&2
    exit 1
fi

printf 'Repository publish check passed: %d assets and %d signatures validated.\n' \
    "$asset_count" "$signature_count"
printf 'All checked files are regular, non-empty, smaller than 2 GiB, and have valid GPG signatures.\n'
