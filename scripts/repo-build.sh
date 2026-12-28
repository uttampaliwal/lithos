#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
#
# Build Lithos PKGBUILDs into a local pacman repository database.
#
# By default, packages are built in dependency order in a clean chroot using
# devtools' extra-x86_64-build. Already-built local lithos-* dependency
# archives are injected into each disposable chroot copy with `-I`. Use
# --local for quick local makepkg builds. Signing is opt-in: set
# LITHOS_GPG_KEY to a GPG key ID/fingerprint to sign packages and the
# repository database. Without it, an unsigned local-development-only database
# is created.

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
DRY_RUN=0
REQUESTED_PACKAGES=()

usage() {
    cat <<'EOF'
Usage: scripts/repo-build.sh [options] [PACKAGE ...]

Build PKGBUILDs under packages/ into build/repo/x86_64/ in dependency order
and update lithos.db.tar.gz with repo-add. With no PACKAGE arguments, all
package directories under packages/ are built. Local dependencies are derived
from `makepkg --printsrcinfo` and the requested/full set is topologically
sorted; cycles and missing local packages fail clearly.

Options:
  --local          Build with local `makepkg --nodeps --noconfirm` instead of
                   the clean chroot (useful for quick development iteration;
                   dependencies are not installed automatically)
  --clean-chroot   Require `extra-x86_64-build` from devtools (default when
                   available; fails if it is missing). For each package,
                   already-built local dependency archives from this run or
                   --repo-dir are passed to the disposable chroot copy with
                   `extra-x86_64-build -- -I <absolute-package-path>`.
  --dry-run, --print-plan
                   Validate PKGBUILDs/metadata, resolve dependency order and
                   print the plan (including clean-chroot -I arguments)
                   without building, creating repo/work directories, or using
                   sudo/devtools. Dependencies that are also built earlier in
                   the same dry-run plan are shown as
                   `planned-archive:<package>`; other local dependencies must
                   already have verified archives in --repo-dir.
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
  scripts/repo-build.sh --dry-run
  scripts/repo-build.sh --local
  scripts/repo-build.sh --local --srcinfo lithpkg lithos-branding
  LITHOS_GPG_KEY=0123456789ABCDEF scripts/repo-build.sh
  scripts/repo-build.sh --clean-chroot lithos-desktop-kde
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
        --dry-run|--print-plan)
            DRY_RUN=1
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
if ((DRY_RUN && UPDATE_SRCINFO)); then
    die "--srcinfo cannot be combined with --dry-run"
fi

if ((DRY_RUN == 0)) && [[ ${EUID} -eq 0 ]]; then
    die "Do not run scripts/repo-build.sh as root; build packages as a regular user (clean-chroot mode uses sudo internally)"
fi

command -v makepkg >/dev/null 2>&1 || die "makepkg not found (install base-devel/pacman)"
command -v bash >/dev/null 2>&1 || die "bash not found"
command -v awk >/dev/null 2>&1 || die "awk not found"
if ((DRY_RUN == 0)); then
    command -v repo-add >/dev/null 2>&1 || die "repo-add not found (install pacman)"
fi

if ((DRY_RUN == 0)) && [[ -n "$GPG_KEY" ]]; then
    command -v gpg >/dev/null 2>&1 || die "gpg is required when LITHOS_GPG_KEY is set"
    gpg --batch --list-secret-keys -- "$GPG_KEY" >/dev/null 2>&1 ||
        die "GPG secret key '$GPG_KEY' was not found in the keyring"
fi

if ((FORCE_LOCAL)); then
    build_mode=local
elif ((FORCE_CHROOT)); then
    if ((DRY_RUN == 0)); then
        command -v extra-x86_64-build >/dev/null 2>&1 ||
            die "--clean-chroot requested, but extra-x86_64-build (devtools) is not installed"
    fi
    build_mode=chroot
elif command -v extra-x86_64-build >/dev/null 2>&1; then
    build_mode=chroot
else
    if ((DRY_RUN == 0)); then
        warn "extra-x86_64-build (devtools) was not found; falling back to local makepkg builds (--local behavior)."
    fi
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

# Collect all local package directories and any explicitly requested external
# package directories, then sort them for deterministic planning.
all_nodes=()
declare -A node_seen=()
if [[ -d "$PACKAGES_DIR" ]]; then
    for pkgbuild in "$PACKAGES_DIR"/*/PKGBUILD; do
        [[ -f "$pkgbuild" ]] || continue
        pkg_dir=${pkgbuild%/PKGBUILD}
        all_nodes+=("$pkg_dir")
        node_seen["$pkg_dir"]=1
    done
fi

requested_nodes=()
declare -A requested_seen=()
if ((${#REQUESTED_PACKAGES[@]} > 0)); then
    for spec in "${REQUESTED_PACKAGES[@]}"; do
        pkg_dir=$(resolve_package_dir "$spec")
        if [[ -z "${requested_seen[$pkg_dir]:-}" ]]; then
            requested_seen["$pkg_dir"]=1
            requested_nodes+=("$pkg_dir")
        fi
        if [[ -z "${node_seen[$pkg_dir]:-}" ]]; then
            node_seen["$pkg_dir"]=1
            all_nodes+=("$pkg_dir")
        fi
    done
else
    if ((${#all_nodes[@]} == 0)); then
        die "No packages found under $PACKAGES_DIR"
    fi
    requested_nodes=("${all_nodes[@]}")
fi

# Sort all_nodes lexically for deterministic metadata loading/error messages.
if ((${#all_nodes[@]} > 0)); then
    mapfile -t all_nodes < <(printf '%s\n' "${all_nodes[@]}" | LC_ALL=C sort -u)
fi

META_DIR=$(mktemp -d "${TMPDIR:-/tmp}/lithos-repo-build.XXXXXX")
trap 'rm -rf -- "$META_DIR"' EXIT

declare -A node_display=()
declare -A node_pkg_names=()
declare -A node_provides=()
declare -A node_dep_tokens=()
declare -A node_local_deps=()
declare -A local_name_to_node=()
META_COUNTER=0

trim_value() {
    local value=$1
    value=${value%$'\r'}
    value=${value#"${value%%[![:space:]]*}"}
    value=${value%"${value##*[![:space:]]}"}
    printf '%s' "$value"
}

node_has_pkgname() {
    local node=$1 name=$2 pkgname
    while IFS= read -r pkgname; do
        [[ -n "$pkgname" ]] || continue
        if [[ "$pkgname" == "$name" ]]; then
            return 0
        fi
    done <<<"${node_pkg_names[$node]:-}"
    return 1
}

display_name() {
    local node=$1
    if [[ -n "${node_display[$node]:-}" ]]; then
        printf '%s' "${node_display[$node]}"
    else
        basename -- "$node"
    fi
}

register_local_name() {
    local name=$1 node=$2 existing
    [[ -n "$name" ]] || return 0
    existing=${local_name_to_node[$name]:-}
    if [[ -n "$existing" && "$existing" != "$node" ]]; then
        die "Duplicate local package name '$name' provided by '$existing' and '$node'"
    fi
    local_name_to_node["$name"]=$node
}

load_node_metadata() {
    local node=$1
    local srcinfo line key value dep
    local deps="" names="" provides=""

    bash -n "$node/PKGBUILD" || die "PKGBUILD syntax check failed for $node/PKGBUILD"
    META_COUNTER=$((META_COUNTER + 1))
    srcinfo="$META_DIR/$META_COUNTER.SRCINFO"
    if ! (cd -- "$node" && makepkg --printsrcinfo) >"$srcinfo"; then
        die "Failed to derive metadata with makepkg --printsrcinfo for $node"
    fi

    while IFS= read -r line || [[ -n "$line" ]]; do
        [[ "$line" =~ ^[[:space:]]*([A-Za-z0-9_]+)[[:space:]]*=[[:space:]]*(.*)$ ]] || continue
        key=${BASH_REMATCH[1]}
        value=$(trim_value "${BASH_REMATCH[2]}")
        [[ -n "$value" ]] || continue

        case "$key" in
            pkgbase)
                node_display["$node"]=$value
                names+="$value"$'\n'
                ;;
            pkgname)
                names+="$value"$'\n'
                ;;
            provides|provides_*)
                dep=${value%%[<>=]*}
                dep=$(trim_value "$dep")
                [[ -n "$dep" ]] && provides+="$dep"$'\n'
                ;;
            depends|depends_*|makedepends|makedepends_*|checkdepends|checkdepends_*)
                dep=${value%%[<>=]*}
                dep=$(trim_value "$dep")
                [[ -n "$dep" ]] && deps+="$dep"$'\n'
                ;;
        esac
    done <"$srcinfo"

    if [[ -z "${node_display[$node]:-}" ]]; then
        node_display["$node"]=$(basename -- "$node")
    fi
    node_dep_tokens["$node"]=${deps%$'\n'}
    node_provides["$node"]=${provides%$'\n'}
    node_pkg_names["$node"]=${names%$'\n'}
}

for node in "${all_nodes[@]}"; do
    load_node_metadata "$node"
done

# Map local names to package directories. pkgbase/pkgname names take priority;
# provides aliases are registered after all package names so an actual package
# name always wins over a provided virtual name.
for node in "${all_nodes[@]}"; do
    while IFS= read -r name; do
        [[ -n "$name" ]] || continue
        register_local_name "$name" "$node"
    done <<<"${node_pkg_names[$node]:-}"
done
for node in "${all_nodes[@]}"; do
    while IFS= read -r name; do
        [[ -n "$name" ]] || continue
        register_local_name "$name" "$node"
    done <<<"${node_provides[$node]:-}"
done

# Classify dependencies into local edges, external packages, or missing local
# packages in the reserved Lithos namespace.
declare -A node_local_seen=()
for node in "${all_nodes[@]}"; do
    local_deps=""
    unset node_local_seen
    declare -A node_local_seen=()
    while IFS= read -r dep; do
        [[ -n "$dep" ]] || continue
        if [[ -n "${local_name_to_node[$dep]:-}" ]]; then
            if [[ -z "${node_local_seen[$dep]:-}" ]]; then
                node_local_seen["$dep"]=1
                local_deps+="$dep"$'\n'
            fi
        elif [[ "$dep" == lithos-* || "$dep" == lithpkg || "$dep" == lithpkg-* ]]; then
            die "Missing local package: '$(display_name "$node")' depends on '$dep', but no package under $PACKAGES_DIR provides it"
        fi
    done <<<"${node_dep_tokens[$node]:-}"
    node_local_deps["$node"]=$local_deps
done

# Deterministic topological sort of the requested package set by display name.
mapfile -t sorted_requested < <(
    for node in "${requested_nodes[@]}"; do
        printf '%s\t%s\n' "$(display_name "$node")" "$node"
    done | LC_ALL=C sort
)
requested_sorted_nodes=()
for entry in "${sorted_requested[@]}"; do
    requested_sorted_nodes+=("${entry#*$'\t'}")
done

declare -A pending_nodes=()
for node in "${requested_sorted_nodes[@]}"; do
    pending_nodes["$node"]=1
done
remaining=("${requested_sorted_nodes[@]}")
ordered_nodes=()

while ((${#remaining[@]} > 0)); do
    picked=-1
    for i in "${!remaining[@]}"; do
        node=${remaining[$i]}
        ready=1
        while IFS= read -r dep; do
            [[ -n "$dep" ]] || continue
            dep_node=${local_name_to_node[$dep]}
            if [[ -n "${pending_nodes[$dep_node]:-}" ]]; then
                ready=0
                break
            fi
        done <<<"${node_local_deps[$node]:-}"
        if ((ready)); then
            picked=$i
            break
        fi
    done

    if ((picked < 0)); then
        cycle_names=()
        for node in "${remaining[@]}"; do
            cycle_names+=("$(display_name "$node")")
        done
        cycle_list=$(printf '%s, ' "${cycle_names[@]}")
        cycle_list=${cycle_list%, }
        die "Dependency cycle detected among local packages: $cycle_list"
    fi

    picked_node=${remaining[$picked]}
    ordered_nodes+=("$picked_node")
    unset "pending_nodes[$picked_node]"
    next_remaining=()
    for i in "${!remaining[@]}"; do
        if ((i != picked)); then
            next_remaining+=("${remaining[$i]}")
        fi
    done
    remaining=("${next_remaining[@]}")
done

# Track local archives built by this invocation so dependency injection
# prefers freshly built packages over older versions already in --repo-dir.
declare -A node_archives=()
declare -A archive_pkgname=()

# Resolve a dependency archive from archives built earlier in this run or from
# --repo-dir. Archives must be regular package files (not symlinks or .sig)
# whose package metadata is readable and matches the dependency or one of the
# dependency node's declared package names.
find_verified_archive() {
    local dep=$1 dep_node=$2
    local file pkgname
    local -a candidates=() sorted_candidates=()

    if [[ -n "${node_archives[$dep_node]:-}" ]]; then
        while IFS= read -r file; do
            [[ -n "$file" ]] || continue
            pkgname=${archive_pkgname[$file]:-}
            [[ -n "$pkgname" ]] || continue
            if [[ "$pkgname" == "$dep" ]]; then
                printf '%s\n' "$file"
                return 0
            fi
        done <<<"${node_archives[$dep_node]}"
        while IFS= read -r file; do
            [[ -n "$file" ]] || continue
            pkgname=${archive_pkgname[$file]:-}
            [[ -n "$pkgname" ]] || continue
            if node_has_pkgname "$dep_node" "$pkgname"; then
                printf '%s\n' "$file"
                return 0
            fi
        done <<<"${node_archives[$dep_node]}"
    fi

    if [[ ! -d "$REPO_DIR" ]]; then
        return 1
    fi
    shopt -s nullglob
    for file in "$REPO_DIR"/*.pkg.tar.*; do
        case "$file" in
            *.sig) continue ;;
        esac
        [[ -f "$file" && ! -L "$file" ]] || continue
        candidates+=("$file")
    done
    shopt -u nullglob
    ((${#candidates[@]} > 0)) || return 1
    mapfile -t sorted_candidates < <(
        printf '%s\n' "${candidates[@]}" | LC_ALL=C sort
    )

    for file in "${sorted_candidates[@]}"; do
        if pkgname=$(pacman -Qqp "$file" 2>/dev/null); then
            pkgname=${pkgname%%$'\n'*}
        else
            continue
        fi
        [[ -n "$pkgname" ]] || continue
        if [[ "$pkgname" == "$dep" ]]; then
            printf '%s\n' "$file"
            return 0
        fi
    done

    for file in "${sorted_candidates[@]}"; do
        if pkgname=$(pacman -Qqp "$file" 2>/dev/null); then
            pkgname=${pkgname%%$'\n'*}
        else
            continue
        fi
        [[ -n "$pkgname" ]] || continue
        if node_has_pkgname "$dep_node" "$pkgname"; then
            printf '%s\n' "$file"
            return 0
        fi
    done

    return 1
}

# Compute the transitive local dependency closure for a package node and build
# the `-I <archive>` argument list for extra-x86_64-build.
RESOLVED_INSTALL_ARGS=()
declare -A PLANNED_DONE=()

resolve_install_args() {
    local node=$1
    local dep dep_node pair archive_path
    local -a pairs=()
    local -A closure_pairs=()
    local -A seen_archive_paths=()

    RESOLVED_INSTALL_ARGS=()

    collect_local_dependencies() {
        local current=$1 current_dep target pair_key
        while IFS= read -r current_dep; do
            [[ -n "$current_dep" ]] || continue
            target=${local_name_to_node[$current_dep]:-}
            [[ -n "$target" ]] || continue
            pair_key="$target|$current_dep"
            if [[ -z "${closure_pairs[$pair_key]:-}" ]]; then
                closure_pairs["$pair_key"]=1
                collect_local_dependencies "$target"
            fi
        done <<<"${node_local_deps[$current]:-}"
    }

    collect_local_dependencies "$node"
    if ((${#closure_pairs[@]} == 0)); then
        return 0
    fi

    mapfile -t pairs < <(
        printf '%s\n' "${!closure_pairs[@]}" | LC_ALL=C sort
    )

    for pair in "${pairs[@]}"; do
        dep_node=${pair%%|*}
        dep=${pair#*|}
        if ((DRY_RUN)) && [[ -n "${PLANNED_DONE[$dep_node]:-}" ]]; then
            archive_path="planned-archive:$dep"
        elif archive_path=$(find_verified_archive "$dep" "$dep_node"); then
            :
        else
            die "Clean-chroot build of '$(display_name "$node")' requires local dependency '$dep' from '$(display_name "$dep_node")', but no verified archive for it is available in $REPO_DIR. Build '$(display_name "$dep_node")' first (or run the full package set) and retry."
        fi

        if [[ -z "${seen_archive_paths[$archive_path]:-}" ]]; then
            seen_archive_paths["$archive_path"]=1
            RESOLVED_INSTALL_ARGS+=("-I" "$archive_path")
        fi
    done
}

if ((DRY_RUN)); then
    if [[ -d "$REPO_DIR" ]]; then
        REPO_DIR=$(cd -- "$REPO_DIR" && pwd)
    fi
    info "Dry run: no packages will be built"
    info "Build mode: $build_mode"
    info "Repository: $REPO_DIR"
    info "Packages: ${#ordered_nodes[@]}"
    printf 'Build plan:\n'
    plan_index=0
    for node in "${ordered_nodes[@]}"; do
        plan_index=$((plan_index + 1))
        printf '  %d. %s (%s)\n' "$plan_index" "$(display_name "$node")" "$node"
        if [[ "$build_mode" == chroot ]]; then
            resolve_install_args "$node"
            if ((${#RESOLVED_INSTALL_ARGS[@]} > 0)); then
                printf '     extra-x86_64-build --'
                for arg in "${RESOLVED_INSTALL_ARGS[@]}"; do
                    printf ' %s' "$arg"
                done
                printf '\n'
            else
                printf '     extra-x86_64-build\n'
            fi
        else
            printf '     makepkg --nodeps --noconfirm\n'
        fi
        PLANNED_DONE["$node"]=1
    done
    exit 0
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

ordered_names=()
for node in "${ordered_nodes[@]}"; do
    ordered_names+=("$(display_name "$node")")
done

info "Build mode: $build_mode"
info "Packages: ${#ordered_nodes[@]}"
info "Build order: ${ordered_names[*]}"
info "Repository: $REPO_DIR"

repo_packages=()

for pkg_dir in "${ordered_nodes[@]}"; do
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
        resolve_install_args "$pkg_dir"
        chroot_args=()
        if ((${#RESOLVED_INSTALL_ARGS[@]} > 0)); then
            chroot_args=(-- "${RESOLVED_INSTALL_ARGS[@]}")
        fi
        info "Building $pkg_name in clean chroot (extra-x86_64-build)..."
        mkdir -p -- "$pkg_out/logs"
        if ! (
            cd -- "$stage_dir"
            PKGDEST="$pkg_out" LOGDEST="$pkg_out/logs" \
                extra-x86_64-build "${chroot_args[@]}"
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
        if pkgname=$(pacman -Qqp "$dest_pkg" 2>/dev/null); then
            pkgname=${pkgname%%$'\n'*}
            [[ -n "$pkgname" ]] && archive_pkgname["$dest_pkg"]=$pkgname
        fi
        if [[ -n "${node_archives[$pkg_dir]:-}" ]]; then
            node_archives["$pkg_dir"]+=$'\n'"$dest_pkg"
        else
            node_archives["$pkg_dir"]=$dest_pkg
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
