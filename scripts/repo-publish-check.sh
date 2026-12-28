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
# repo-add output with its `lithos.db -> lithos.db.tar.gz` symlinks. Only flat
# lithos.db/lithos.files names (plus .sig) are accepted; raw
# lithos.db.tar.*/lithos.files.tar.* duplicates are rejected.
#
# Every detached GPG signature must come from the explicitly pinned fingerprint
# (--gpg-key or LITHOS_GPG_KEY); ambient default-keyring trust is not enough.
# It verifies regular non-empty files, valid signatures from that key, the
# 2 GiB per-asset limit, and bidirectional lithos.db <-> package consistency.

set -euo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
REPO_ROOT=$(cd -- "$SCRIPT_DIR/.." && pwd)

REPO_DIR="${LITHOS_REPO_DIR:-${REPO_DIR:-$REPO_ROOT/build/repo/x86_64}}"
MAX_ASSET_BYTES=$((2 * 1024 * 1024 * 1024))
EXPECTED_GPG_KEY="${LITHOS_GPG_KEY:-}"

usage() {
    cat <<'EOF'
Usage: scripts/repo-publish-check.sh [--repo-dir DIR] [--gpg-key FINGERPRINT]

Validate that a repository staging directory is safe to publish to GitHub
Releases (ADR-0013).

Required files in DIR:
  lithos.db, lithos.db.sig, lithos.files, lithos.files.sig
  at least one package archive (*.pkg.tar.*) and its matching *.sig

Every checked asset must be a regular, non-empty file (symlinks are rejected),
have a valid detached GPG signature from the pinned fingerprint, and be
smaller than 2 GiB (2147483648 bytes; the exact cap fails).

The directory must contain only flat metadata names: lithos.db and
lithos.files (plus .sig). Symlinks and raw repo-add duplicates such as
lithos.db.tar.gz or lithos.files.tar.* are rejected.

Bidirectional database validation:
  - every package archive (*.pkg.tar.*) in DIR must be listed in lithos.db
    via its %FILENAME% entry
  - every lithos.db package entry must exist as a regular file in DIR

Signature pinning is mandatory: pass --gpg-key or set LITHOS_GPG_KEY to the
expected 40- or 64-hex signer fingerprint. The public key must be present in
the active GPG keyring (GNUPGHOME). Signatures from any other key fail, even
when that key is also present in the same keyring.

Options:
  --repo-dir DIR    Directory to check (default: build/repo/x86_64)
  --gpg-key FPR     Expected signer GPG fingerprint (default: $LITHOS_GPG_KEY)
  -h, --help        Show this help

Example:
  mkdir -p build/publish
  cp -L build/repo/x86_64/lithos.db build/repo/x86_64/lithos.db.sig \
        build/repo/x86_64/lithos.files build/repo/x86_64/lithos.files.sig \
        build/repo/x86_64/*.pkg.tar.* build/publish/
  GNUPGHOME=/path/to/verification-keyring \
    scripts/repo-publish-check.sh --repo-dir build/publish \
      --gpg-key 0123456789ABCDEF0123456789ABCDEF01234567

Note: copying `lithos.db.sig` etc. with `cp -L` yields flat regular files;
do not upload the raw repo-add symlinks or copy `lithos.db.tar.*` alongside
the flat aliases.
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
        --gpg-key)
            (($# >= 2)) || die "--gpg-key requires a fingerprint argument"
            EXPECTED_GPG_KEY="$2"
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

[[ -n "$EXPECTED_GPG_KEY" ]] ||
    die "expected GPG fingerprint is required: pass --gpg-key FINGERPRINT or set LITHOS_GPG_KEY"

EXPECTED_GPG_KEY=$(printf '%s' "$EXPECTED_GPG_KEY" | tr '[:lower:]' '[:upper:]')
if [[ ! "$EXPECTED_GPG_KEY" =~ ^[0-9A-F]{40}$ && ! "$EXPECTED_GPG_KEY" =~ ^[0-9A-F]{64}$ ]]; then
    die "expected GPG fingerprint must be 40 or 64 hex characters (got: $EXPECTED_GPG_KEY)"
fi

[[ -d "$REPO_DIR" ]] || die "Repository directory not found: $REPO_DIR"
command -v gpg >/dev/null 2>&1 || die "gpg not found (install gnupg)"
command -v tar >/dev/null 2>&1 || die "tar not found"
command -v awk >/dev/null 2>&1 || die "awk not found"
REPO_DIR=$(cd -- "$REPO_DIR" && pwd)

if ! gpg --batch --list-keys -- "$EXPECTED_GPG_KEY" >/dev/null 2>&1; then
    die "pinned GPG fingerprint $EXPECTED_GPG_KEY was not found in the active keyring (check GNUPGHOME)"
fi

error_count=0
asset_count=0
signature_count=0
declare -a publish_assets=()
declare -A staged_packages=()
declare -A db_packages=()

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
    local line
    local found_valid=0
    local signer_fpr
    local primary_fpr
    local -a fields

    if ! output=$(gpg --batch --status-fd=1 --verify "$sig" "$asset" 2>&1); then
        fail "invalid GPG signature for ${asset##*/} (${sig##*/})"
        while IFS= read -r line; do
            [[ -n "$line" ]] && printf '  %s\n' "$line" >&2
        done <<<"$output"
        return 1
    fi

    while IFS= read -r line; do
        fields=()
        read -r -a fields <<<"$line" || true
        if [[ "${fields[0]:-}" != "[GNUPG:]" || "${fields[1]:-}" != "VALIDSIG" ]]; then
            continue
        fi
        found_valid=1
        signer_fpr=${fields[2]:-}
        primary_fpr=${fields[$((${#fields[@]} - 1))]:-}
        signer_fpr=${signer_fpr^^}
        primary_fpr=${primary_fpr^^}
        if [[ "$signer_fpr" != "$EXPECTED_GPG_KEY" && "$primary_fpr" != "$EXPECTED_GPG_KEY" ]]; then
            fail "signature for ${asset##*/} was made by $signer_fpr (primary $primary_fpr), which does not match pinned fingerprint $EXPECTED_GPG_KEY"
            return 1
        fi
    done <<<"$output"

    if ((found_valid == 0)); then
        fail "GPG did not report VALIDSIG for ${asset##*/} (${sig##*/})"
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

check_database_consistency() {
    local db="$REPO_DIR/lithos.db"
    local listing
    local entry
    local content
    local filename
    local staged_path
    local db_package_count=0

    # Missing/symlinked/empty lithos.db has already been reported above.
    if [[ -L "$db" || ! -f "$db" || ! -s "$db" ]]; then
        return 0
    fi

    if ! listing=$(tar -tf "$db" 2>/dev/null); then
        fail "lithos.db is not a readable tar archive"
        return 0
    fi

    while IFS= read -r entry; do
        [[ "$entry" == */desc ]] || continue
        if ! content=$(tar -xOf "$db" "$entry" 2>/dev/null); then
            fail "cannot read $entry from lithos.db"
            continue
        fi

        filename=$(printf '%s\n' "$content" | awk '
            $0 == "%FILENAME%" { want = 1; next }
            want && length($0) > 0 {
                sub(/\r$/, "")
                print
                exit
            }
        ')
        if [[ -z "$filename" ]]; then
            fail "lithos.db entry ${entry%/desc} has no %FILENAME%"
            continue
        fi
        if [[ "$filename" == */* || "$filename" == "." || "$filename" == ".." ]]; then
            fail "lithos.db contains unsafe package archive filename: $filename"
            continue
        fi
        if [[ -n "${db_packages[$filename]+x}" ]]; then
            fail "lithos.db lists duplicate package archive filename: $filename"
            continue
        fi

        db_packages["$filename"]=1
        db_package_count=$((db_package_count + 1))

        staged_path="$REPO_DIR/$filename"
        if [[ -L "$staged_path" ]]; then
            fail "lithos.db lists $filename but the staging path is a symlink"
        elif [[ ! -e "$staged_path" ]]; then
            fail "lithos.db lists $filename but the archive is missing from the staging directory"
        elif [[ ! -f "$staged_path" ]]; then
            fail "lithos.db lists $filename but it is not a regular file"
        fi
    done <<<"$listing"

    if ((db_package_count == 0)); then
        fail "lithos.db contains no package entries"
    fi

    for filename in "${!staged_packages[@]}"; do
        if [[ -z "${db_packages[$filename]+x}" ]]; then
            fail "package archive $filename is present in the staging directory but is not listed in lithos.db"
        fi
    done
}

# Required repository metadata aliases.
publish_assets+=(
    "$REPO_DIR/lithos.db"
    "$REPO_DIR/lithos.files"
)

# Raw repo-add archive names must not remain alongside the flat aliases: they
# are duplicate metadata that can go stale or be uploaded by mistake.
shopt -s nullglob
for raw_metadata in "$REPO_DIR"/lithos.db.tar* "$REPO_DIR"/lithos.files.tar*; do
    fail "unexpected raw repo-add metadata ${raw_metadata##*/}; stage only flat lithos.db/lithos.files (and their .sig) without duplicate .tar.* files"
done
shopt -u nullglob

# Package archives.
package_count=0
shopt -s nullglob
for pkgfile in "$REPO_DIR"/*.pkg.tar.*; do
    case "$pkgfile" in
        *.sig) continue ;;
    esac
    publish_assets+=("$pkgfile")
    package_count=$((package_count + 1))
    staged_packages["${pkgfile##*/}"]=1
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
printf '    Pinned signer fingerprint: %s\n' "$EXPECTED_GPG_KEY"
for asset in "${publish_assets[@]}"; do
    check_asset_and_signature "$asset"
done
check_database_consistency

if ((error_count > 0)); then
    printf 'Repository publish check FAILED with %d error(s).\n' "$error_count" >&2
    exit 1
fi

printf 'Repository publish check passed: %d assets and %d signatures validated.\n' \
    "$asset_count" "$signature_count"
printf 'All checked files are regular, non-empty, smaller than 2 GiB, and signed by %s.\n' \
    "$EXPECTED_GPG_KEY"
printf 'lithos.db and staged package archives match bidirectionally.\n'
