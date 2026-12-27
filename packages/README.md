# Lithos Packages

PKGBUILDs for the future signed `[lithos]` repository. Phase 1 Batch 1A starts
with three packages; the ISO still uses loose `iso/airootfs/` files until the
Phase 1B migration.

| Package | Version | Installed paths |
|---------|---------|-----------------|
| `lithpkg` | `1.0.0-1` | `/usr/bin/lithpkg` |
| `lithos-branding` | `0.2.0-1` | `/usr/share/lithos/{os-release,branding.json}`, `/usr/share/wallpapers/lithos/`, `/usr/share/libalpm/hooks/lithos-os-release.hook`, `/usr/share/libalpm/scripts/lithos-os-release` |
| `lithos-skel` | `0.2.0-1` | `/usr/share/lithos/skel/` |

## Source layout and single source of truth

- `packages/lithpkg/lithpkg.py` is a symlink to `tools/lithpkg/lithpkg.py`.
  The live ISO mirror at `iso/airootfs/usr/local/bin/lithpkg` is intentionally
  still present and byte-identical (verified by `make check`) until Phase 1B
  installs the package from `[lithos]`.
- `packages/lithos-branding/` ships its own `os-release`, `branding.json`,
  hook, and helper script; its wallpaper and metadata files are symlinks to the
  canonical `iso/airootfs/usr/share/wallpapers/lithos/` assets.
- `packages/lithos-skel/` uses package-local symlinks to the canonical dotfiles
  under `iso/airootfs/usr/share/lithos/skel/`.

`scripts/repo-build.sh` copies each package directory into a staging tree with
`cp -RL`, dereferencing symlinks so local `makepkg` and clean-chroot
`extra-x86_64-build` runs see real source files. Do not duplicate file contents
inside `packages/`; edit the canonical source instead.

## Building and validation

```bash
# Quick unsigned local build into build/repo/x86_64/
make repo-build REPO_ARGS=--local

# Clean-chroot build (requires devtools + sudo)
make repo-build

# Validate all PKGBUILDs without modifying .SRCINFO
make check

# Regenerate .SRCINFO files after intentional PKGBUILD changes
scripts/repo-build.sh --local --srcinfo
```

`make check` validates every `packages/*/PKGBUILD` with `bash -n`,
`makepkg --printsrcinfo` (and fails if `.SRCINFO` is stale), runs `namcap
PKGBUILD` when installed, and verifies distro version sync across
`Makefile`, `iso/profiledef.sh`,
`iso/airootfs/root/customize_airootfs.sh`,
`packages/lithos-branding/os-release`,
`packages/lithos-branding/branding.json`, and
`packages/lithos-branding/PKGBUILD`.

`scripts/repo-build.sh` is unsigned by default and prints an explicit
local-development-only warning. Set `LITHOS_GPG_KEY` to a GPG key ID or
fingerprint to sign package archives and the database with `repo-add -s -v`.
No production signing key is stored in this repository.

## File-ownership rules

- `lithos-branding` never packages `/usr/lib/os-release` or `/etc/os-release`
  (owned by `filesystem`); its pacman hook atomically refreshes
  `/usr/lib/os-release` from `/usr/share/lithos/os-release`.
- `lithos-skel` never packages `/etc/skel/.bashrc` (owned by `bash`) or
  `/etc/skel/` itself; live/installer deployment copies from
  `/usr/share/lithos/skel/`.
- `lithpkg` installs to `/usr/bin/lithpkg`, not `/usr/local/bin/lithpkg`.

## Still pending for Phase 1

- `lithos-keyring`, `lithos-mirrorlist`, `lithos-sddm-theme`,
  `lithos-plymouth-theme`, `lithos-desktop-kde`, and `lithos-hooks`
- production signing key workflow and `[lithos]` repository hosting
- switching `iso/pacman.conf` / package lists to `[lithos]` and deleting the
  live `iso/airootfs/usr/local/bin/lithpkg` mirror
