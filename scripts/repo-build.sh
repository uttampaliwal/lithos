#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
#
# Build Lithos PKGBUILDs into a local pacman repository database.
#
# By default, packages are built in a clean chroot using devtools'
# extra-x86_64-build. Use --local for quick local makepkg builds.
# Signing is opt-in: set LITHOS_GPG_KEY to a GPG key ID/fingerprint to sign
# packages and the repository database. Without it, an unsigned
# local-development-only database is created.

set -euo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
REPO_ROOT=$(cd -- "$SCRIPT_DIR/.." && pwd)
PACKAGES_DIR="$REPO_ROOT/packages"

REPO_DIR="${LITHOS_REPO_DIR:-${REPO_DIR:-$REPO_ROOT/build/repo/x86_64}}"
WORK_DIR="${LITHOS_REPO_WORK_DIR:-$REPO_ROOT/build/work}"
GPG_KEY="${LITHOS_GPG_KEY:-}"

FORCE_LOCAL=0
FORCE_CHROOT=0
UPDATE_SRCINFO=0
REQUESTED_PACKAGES=()

usage() {
    cat <<'EOF'
Usage: scripts/repo-build.sh [options] [PACKAGE ...]

Build PKGBUILDs under packages/ into build/repo/x86_64/ and update
lithos.db.tar.gz with repo-add. With no PACKAGE arguments, all package
directories under packages/ are built.

Options:
  --local          Build with local `makepkg --nodeps --noconfirm` instead of
                   the clean chroot (useful for quick development iteration;
                   dependencies are not installed automatically)
  --clean-chroot   Require `extra-x86_64-build` from devtools (default when
                   available; fails if it is missing)
  --srcinfo        Regenerate each package's .SRCINFO (default only validates
                   `makepkg --printsrcinfo` without modifying the tree)
  --repo-dir DIR   Output repository directory (default: build/repo/x86_64)
  -h, --help       Show this help

Environment:
  LITHOS_GPG_KEY   GPG key ID/fingerprint used to sign packages and the
                   repository database. If unset, the repository is UNSIGNED
                   and intended for local development only.
  LITHOS_REPO_DIR  Alternative to --repo-dir
  LITHOS_REPO_WORK_DIR
                   Intermediate build/working directory (default: build/work)

Examples:
  scripts/repo-build.sh --local
  scripts/repo-build.sh --local --srcinfo lithpkg lithos-branding
  LITHOS_GPG_KEY=0123456789ABCDEF scripts/repo-build.sh
EOF
}

die() {
    printf 'ERROR: %s\n' "$*" >&2
    exit 1
}

warn() {
    printf 'WARNING: %s\n' "$*" >&2
}

info() {
    printf '==> %s\n' "$*"
}

while (($# > 0)); do
    case "$1" in
        --local)
            FORCE_LOCAL=1
            shift
            ;;
        --clean-chroot)
            FORCE_CHROOT=1
            shift
            ;;
        --srcinfo)
            UPDATE_SRCINFO=1
            shift
            ;;
        --repo-dir)
            (($# >= 2)) || die "--repo-dir requires a directory argument"
            REPO_DIR="$2"
            shift 2
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        --)
            shift
            REQUESTED_PACKAGES+=("$@")
            break
            ;;
        -*)
            die "Unknown option: $1 (use --help)"
            ;;
        *)
            REQUESTED_PACKAGES+=("$1")
            shift
            ;;
    esac
done

if ((FORCE_LOCAL && FORCE_CHROOT)); then
    die "--local and --clean-chroot cannot be used together"
fi

if [[ ${EUID} -eq 0 ]]; then
    die "Do not run scripts/repo-build.sh as root; build packages as a regular user (clean-chroot mode uses sudo internally)"
fi

command -v makepkg >/dev/null 2>&1 || die "makepkg not found (install base-devel/pacman)"
command -v repo-add >/dev/null 2>&1 || die "repo-add not found (install pacman)"
command -v bash >/dev/null 2>&1 || die "bash not found"

if [[ -n "$GPG_KEY" ]]; then
    command -v gpg >/dev/null 2>&1 || die "gpg is required when LITHOS_GPG_KEY is set"
    gpg --batch --list-secret-keys -- "$GPG_KEY" >/dev/null 2>&1 ||
        die "GPG secret key '$GPG_KEY' was not found in the keyring"
fi

if ((FORCE_LOCAL)); then
    build_mode=local
elif ((FORCE_CHROOT)); then
    command -v extra-x86_64-build >/dev/null 2>&1 ||
        die "--clean-chroot requested, but extra-x86_64-build (devtools) is not installed"
    build_mode=chroot
elif command -v extra-x86_64-build >/dev/null 2>&1; then
    build_mode=chroot
else
    warn "extra-x86_64-build (devtools) was not found; falling back to local makepkg builds (--local behavior)."
    build_mode=local
fi

resolve_package_dir() {
    local spec=$1
    if [[ -d "$spec" && -f "$spec/PKGBUILD" ]]; then
        (cd -- "$spec" && pwd)
    elif [[ -d "$PACKAGES_DIR/$spec" && -f "$PACKAGES_DIR/$spec/PKGBUILD" ]]; then
        (cd -- "$PACKAGES_DIR/$spec" && pwd)
    else
        die "No PKGBUILD found for package '$spec'"
    fi
}

package_dirs=()
if ((${#REQUESTED_PACKAGES[@]} > 0)); then
    for spec in "${REQUESTED_PACKAGES[@]}"; do
        package_dirs+=("$(resolve_package_dir "$spec")")
    done
else
    for pkgbuild in "$PACKAGES_DIR"/*/PKGBUILD; do
        [[ -f "$pkgbuild" ]] || continue
        package_dirs+=("${pkgbuild%/PKGBUILD}")
    done
    ((${#package_dirs[@]} > 0)) || die "No packages found under $PACKAGES_DIR"
fi

mkdir -p -- "$REPO_DIR" "$WORK_DIR"
REPO_DIR=$(cd -- "$REPO_DIR" && pwd)
WORK_DIR=$(cd -- "$WORK_DIR" && pwd)
DB_PATH="$REPO_DIR/lithos.db.tar.gz"

if [[ -z "$GPG_KEY" ]]; then
    printf '%s\n' \
        '========================================================================' \
        'WARNING: LITHOS_GPG_KEY is not set.' \
        'Building an UNSIGNED local-development-only repository.' \
        'Do NOT publish this database or use it for production packages.' \
        "Repository directory: $REPO_DIR" \
        '========================================================================' >&2
fi

info "Build mode: $build_mode"
info "Packages: ${#package_dirs[@]}"
info "Repository: $REPO_DIR"

repo_packages=()

for pkg_dir in "${package_dirs[@]}"; do
    pkg_name=$(basename -- "$pkg_dir")
    info "Processing $pkg_name..."

    bash -n "$pkg_dir/PKGBUILD"

    srcinfo_tmp="$WORK_DIR/$pkg_name.SRCINFO"
    mkdir -p -- "$WORK_DIR"
    (cd -- "$pkg_dir" && makepkg --printsrcinfo) >"$srcinfo_tmp"
    if ((UPDATE_SRCINFO)); then
        install -m 0644 -- "$srcinfo_tmp" "$pkg_dir/.SRCINFO"
        info "Updated $pkg_dir/.SRCINFO"
    elif [[ -f "$pkg_dir/.SRCINFO" ]] && ! cmp -s "$srcinfo_tmp" "$pkg_dir/.SRCINFO"; then
        warn "$pkg_dir/.SRCINFO is out of date; rerun with --srcinfo to update it."
    fi

    if command -v namcap >/dev/null 2>&1; then
        info "Running namcap on $pkg_name/PKGBUILD"
        (cd -- "$pkg_dir" && namcap PKGBUILD)
    fi

    stage_dir="$WORK_DIR/staging/$pkg_name"
    rm -rf -- "$stage_dir"
    mkdir -p -- "$stage_dir"
    # Dereference package-local symlinks into the staging directory so both
    # local makepkg runs and clean-chroot bind mounts see real source files.
    cp -RL -- "$pkg_dir/." "$stage_dir/"
    rm -rf -- "$stage_dir/src" "$stage_dir/pkg"
    find "$stage_dir" -maxdepth 1 -type f \
        \( -name '*.pkg.tar.*' -o -name '*.pkg.tar.*.sig' \) -delete

    pkg_out="$WORK_DIR/packages/$pkg_name"
    rm -rf -- "$pkg_out"
    mkdir -p -- "$pkg_out"

    if [[ "$build_mode" == chroot ]]; then
        info "Building $pkg_name in clean chroot (extra-x86_64-build)..."
        mkdir -p -- "$pkg_out/logs"
        if ! (
            cd -- "$stage_dir"
            PKGDEST="$pkg_out" LOGDEST="$pkg_out/logs" extra-x86_64-build
        ); then
            die "Clean-chroot build failed for $pkg_name"
        fi
    else
        info "Building $pkg_name locally (makepkg --nodeps --noconfirm)..."
        if ! (
            cd -- "$stage_dir"
            PKGDEST="$pkg_out" makepkg --nodeps --noconfirm
        ); then
            die "Local build failed for $pkg_name"
        fi
    fi

    built_pkgs=()
    while IFS= read -r -d '' pkgfile; do
        built_pkgs+=("$pkgfile")
    done < <(
        find "$pkg_out" -maxdepth 1 -type f \
            -name '*.pkg.tar.*' ! -name '*.sig' -print0
    )
    if ((${#built_pkgs[@]} == 0)); then
        # Some makechrootpkg/devtools configurations drop archives in the
        # working directory instead of honoring PKGDEST.
        while IFS= read -r -d '' pkgfile; do
            built_pkgs+=("$pkgfile")
        done < <(
            find "$stage_dir" -maxdepth 1 -type f \
                -name '*.pkg.tar.*' ! -name '*.sig' -print0
        )
        if ((${#built_pkgs[@]} > 0)); then
            info "Package archive(s) were written to $stage_dir instead of PKGDEST; collecting from build directory"
        fi
    fi
    ((${#built_pkgs[@]} > 0)) || die "No package archives were produced for $pkg_name"

    for pkgfile in "${built_pkgs[@]}"; do
        if command -v namcap >/dev/null 2>&1; then
            info "Running namcap on $(basename -- "$pkgfile")"
            namcap "$pkgfile"
        fi

        if [[ -n "$GPG_KEY" ]]; then
            info "Signing $(basename -- "$pkgfile") with key $GPG_KEY"
            gpg --yes --no-armor --detach-sign \
                --local-user "$GPG_KEY" "$pkgfile"
        fi

        dest_pkg="$REPO_DIR/$(basename -- "$pkgfile")"
        rm -f -- "$dest_pkg" "${dest_pkg}.sig"
        cp -f -- "$pkgfile" "$dest_pkg"
        if [[ -n "$GPG_KEY" ]]; then
            cp -f -- "${pkgfile}.sig" "${dest_pkg}.sig"
        fi
        repo_packages+=("$dest_pkg")
    done
done

if [[ -n "$GPG_KEY" ]]; then
    info "Updating signed repository database $DB_PATH"
    repo-add --sign --verify --include-sigs --key "$GPG_KEY" \
        --nocolor "$DB_PATH" "${repo_packages[@]}"
else
    # Never leave stale signatures next to an unsigned development database.
    rm -f -- \
        "$DB_PATH.sig" \
        "$REPO_DIR/lithos.files.tar.gz.sig" \
        "$REPO_DIR/lithos.db.sig" \
        "$REPO_DIR/lithos.files.sig"
    info "Updating unsigned repository database $DB_PATH"
    repo-add --nocolor "$DB_PATH" "${repo_packages[@]}"
fi

info "Built packages:"
for pkgfile in "${repo_packages[@]}"; do
    printf '  - %s\n' "$pkgfile"
done
if [[ -n "$GPG_KEY" ]]; then
    info "Signed repository database: $DB_PATH.sig"
else
    warn "Repository database is UNSIGNED (local development only)."
fi
