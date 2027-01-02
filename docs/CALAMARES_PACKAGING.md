# Calamares Packaging Plan and Phase 2B-1 Status

**Status (2026-12-31): Phase 2B-1 package sources are implemented in-tree.**
`packages/lithos-calamares/` and `packages/lithos-calamares-config/` now contain
PKGBUILDs, generated `.SRCINFO`, and package tests. The config package was
built locally with `makepkg --nodeps --noconfirm`, extracted, and its installed
CLI symlinks/import layout were smoke-tested. The heavy C++ package has **not**
yet been clean-chroot built, signed, or published, and Phase 2B-2 has **not**
wired either package into `iso/packages.x86_64.*` or the live launcher.

This document records the repository-availability check, pinned upstream
source, verified dependencies and edge cases, package layout, test policy, and
the clean-chroot packaging gates that must pass before publication.

## 1. Availability check

On 2026-12-29, against the configured Arch repositories on the build host:

```console
$ pacman -Si calamares
error: package 'calamares' was not found
$ pacman -Ss '^calamares$'
# (no output)
```

Calamares is **not packaged in the official Arch repositories**. It must not be
fetched from the AUR during ISO builds, and the live ISO must not depend on an
unpackaged host installation. The integration path is a pinned upstream source
PKGBUILD built in a clean chroot, plus a Lithos configuration package sourced
from `installer/calamares/`.

## 2. Pinned upstream release and signature status

- **Project:** Calamares (`https://github.com/calamares/calamares`)
- **Pinned tag:** `v3.3.14` (released 2025-02-20)
- **Source archive:**
  `https://github.com/calamares/calamares/releases/download/v3.3.14/calamares-3.3.14.tar.gz`
- **Archive size:** 4,820,523 bytes
- **Verified SHA-256:**
  `5547f80db067dea923ae693ba6bb88eb2b2eeac1da3ebec42fce453e31c290c0`
  (downloaded and checked on 2026-12-29; rechecked while authoring the package)
- **Detached signature:**
  `https://github.com/calamares/calamares/releases/download/v3.3.14/calamares-3.3.14.tar.gz.asc`
- **Signature SHA-256:**
  `1dcf71c518ca9a08f62ad6c6532001c46a72505bac7452e52c567cbd3021a076`
- The signature was made by Ed25519 subkey
  `6D98B995A1CA6CE4BB906518C7AA337DFA13881E`, a subkey of primary key
  `00ACD15E25A79FEE028B0EE57FEA3DA6169C77D6` (Adriaan de Groot).

**The `.asc` is intentionally not yet listed in the PKGBUILD `source=()`
array.** The available keys.openpgp.org material lacked a user ID; GnuPG did
not import it and local verification failed with
`NO_PUBKEY C7AA337DFA13881E`. Because `makepkg` treats a listed `.asc` as a
source signature and fails without a trusted key, adding it now would make
clean-chroot builds fail for a reason unrelated to the source archive. The
archive SHA-256 remains pinned and verified.

Before publication, the maintainer must:

1. Obtain the primary key from an independent, UID-bearing channel and verify
   the primary fingerprint `00ACD15E25A79FEE028B0EE57FEA3DA6169C77D6` and
   signing subkey `6D98B995A1CA6CE4BB906518C7AA337DFA13881E`.
2. Verify out-of-band that the UID belongs to the Calamares release maintainer.
3. Run:

   ```bash
   gpg --verify calamares-3.3.14.tar.gz.asc calamares-3.3.14.tar.gz
   ```

4. Add the `.asc` after the tarball in `source=()`, add
   `validpgpkeys=('00ACD15E25A79FEE028B0EE57FEA3DA6169C77D6')` (makepkg maps a
   signing subkey's `VALIDSIG` to the primary fingerprint when present),
   regenerate `.SRCINFO`, and record the successful command/output here.

## 3. Verified upstream behavior and configuration edge cases

The v3.3.14 source was inspected under
`/tmp/opencode/calamares-check/calamares-3.3.14/`.

### 3.1 Settings and module search

- `settings.conf` supports only `show` and `exec` sequence entries plus
  instance/module metadata. It has no per-module conditional execution.
- `modules-search: [ local ]` resolves modules from
  `Calamares::systemLibDir()/calamares/modules`, i.e.
  `/usr/lib/calamares/modules`.
- Settings candidates include `/etc/calamares/settings.conf` then
  `/usr/share/calamares/settings.conf`.
- Module configuration candidates include
  `/etc/calamares/modules/<file>` then
  `/usr/share/calamares/modules/<file>`.
- Branding is loaded from
  `/usr/share/calamares/branding/<component>/branding.desc` after the
  `/etc/calamares` candidate.

### 3.2 `removeuser` scope and missing-user behavior

- There is no conditional execution in `settings.conf`, so `removeuser` runs in
  both Offline and Online installs.
- `RemoveUserJob::exec()` returns `Calamares::JobResult::ok()` even when
  `userdel -f -r <username>` fails; failures are only warned. An empty
  `username` is ignored with success. A missing live account therefore does not
  fail the Calamares job.
- The upstream `removeuser.schema.yaml` allows only required string key
  `username`; Lithos' `modules/removeuser.conf` validates against that schema.
- `lithos_postinstall` and `lithos_verify` remain the fail-closed enforcement
  that no live account, home, password hash, or group membership survives.

### 3.3 `users.conf` schema and reserved names

The upstream `users.schema.yaml` sets `additionalProperties: false` and accepts
the keys used by Lithos: `defaultGroups`, `sudoersGroup`,
`sudoersConfigureWithGroup`, `autologinGroup`, `setRootPassword`,
`doAutologin`, `allowWeakPasswords`, `allowWeakPasswordsDefault`, `user`, and
`hostname`.

Upstream `Config.cpp` always forbids `root` and `nobody`, then appends
configured `user.forbidden_names`. Lithos therefore reserves `lithos` in
addition to the upstream names. The Lithos `users.conf` validates against the
pinned v3.3.14 schema.

The selected username rules implemented in `accounts.py` match the Calamares
users module regex `^[a-z_][a-z0-9_-]*\$?$` with a 31-character limit and
reserve `lithos`, `root`, and `nobody`.

### 3.4 Python module installation and imports

- Python job modules are installed as whole top-level directory contents into
  `/usr/lib/calamares/modules/<module-name>/`.
- Non-`.conf` files install when the Python interface is enabled; `.conf` files
  install to `/usr/share/calamares/modules/` only when `INSTALL_CONFIG=ON`.
- The Python job's working directory is its module directory, but Lithos
  wrappers explicitly add both the source `modules/` directory and the
  installed `/usr/lib/lithos-calamares` directory to `sys.path`.
- The pure `lithos_installer` core is therefore installed outside the Calamares
  module scan path, avoiding an extra directory without `module.desc`.

### 3.5 Schema validation result

Using `python-yaml` and `python-jsonschema` against the extracted v3.3.14 tree:

- Lithos `installer/calamares/modules/users.conf` passes
  `src/modules/users/users.schema.yaml`.
- Lithos `installer/calamares/modules/removeuser.conf` passes
  `src/modules/removeuser/removeuser.schema.yaml`.
- The upstream default configuration loop passes 28 module configs.
- `src/modules/unpackfsc/unpackfsc.conf` fails because v3.3.14 ships an
  old top-level example while its schema expects an `unpack` list. The package
  check explicitly skips only that known upstream mismatch; Gentoo's test
  exclusions also skip `validate-unpackfsc-unpackfsc`.

## 4. Build dependencies verified in Arch repositories

The following package names were verified with `pacman -Si` on 2026-12-29/31.
The PKGBUILD separates linked runtime dependencies from build-only tools.

| Arch package | Role |
|--------------|------|
| `cmake`, `ninja`, `pkgconf` | Configure/build tools |
| `extra-cmake-modules` | KF6 CMake macros (`ECM >= 5.240`) |
| `qt6-base` | Qt6 Core, Concurrent, DBus, Gui, Network, Widgets, Xml, Test |
| `qt6-svg` | Qt6 Svg |
| `qt6-declarative` | Qt6 Quick/QuickWidgets for `WITH_QML=ON` |
| `qt6-tools` | LinguistTools and translation tooling |
| `yaml-cpp` | Required YAML parser |
| `polkit-qt6` | CMake/Polkit policy install integration (build-only; no direct link found) |
| `polkit` | Runtime policy/elevation support |
| `kcoreaddons` | Required KF6 CoreAddons |
| `kcrash` | KCrash when `BUILD_CRASH_REPORTING=ON` |
| `ki18n`, `kwidgetsaddons` | KPMcore/KF6 integration and module support |
| `python` | Interpreter and development headers for Python job modules |
| `python-yaml`, `python-jsonschema` | Schema validator check dependencies |
| `gettext` | Python module translation compilation |
| `kpmcore` | Partition module backend |
| `libpwquality` | Optional users password-quality support; enabled because present |
| `icu` | Optional username transliteration; enabled because present |
| `parted` | `libparted` support in welcome checks |
| `rsync`, `squashfs-tools` | `unpackfs` backends; declared by the config package |
| `efibootmgr`, `btrfs-progs`, `dosfstools`, `grub` | Optional module/runtime tools |

`ckbcomp` is used by the keyboard module for its optional layout preview, but
it is **not available in the official Arch repositories configured by
`iso/pacman.conf`** (a host-only Chaotic-AUR entry was visible on one build
machine). It is therefore intentionally absent from the PKGBUILD dependency
arrays; Calamares logs a warning and disables that preview when the tool is
missing. The dependency gate also accepts virtual provides such as `awk`
(provided by `gawk`).

`python-pybind11` is **not** a dependency: Calamares bundles pybind11 under
`3rdparty/pybind11` and uses it with `-DWITH_PYBIND11=ON`. AppStream, Plasma
Look-and-Feel, and interactive-terminal dependencies are intentionally not
enabled; the corresponding optional modules are skipped by upstream CMake when
their extra dependencies are absent.

## 5. Phase 2B-1 package layout

### 5.1 `packages/lithos-calamares`

This package builds upstream Calamares and installs the normal upstream
runtime, libraries, CMake metadata, desktop file, man page, icon, Polkit policy,
C++ modules, and Python modules. It:

- pins `pkgver=3.3.14` and the archive SHA-256;
- sets `provides=("calamares=3.3.14")` and `conflicts=('calamares')`;
- uses `arch=('x86_64')`;
- builds with Qt6, QML, Python, bundled pybind11, Polkit, and KCrash enabled;
- sets `INSTALL_CONFIG=OFF` so upstream sample `settings.conf` and module
  `.conf` files cannot collide with `lithos-calamares-config`;
- sets `BUILD_TESTING=OFF` and `BUILD_SCHEMA_TESTING=OFF` for the package build,
  then runs the deterministic schema validator in `check()`;
- installs upstream and bundled third-party license files.

The full upstream CTest suite is host-dependent (module load/execution,
network, partition devices, hostname mutation, display-manager access, and
known schema/load cases). It is therefore not run inside the package build.
The clean-chroot compile, `check()` schema loop, and archive `namcap` remain
package gates; the broader suite should be run manually on an integration host
when changing the build options.

### 5.2 `packages/lithos-calamares-config`

This `arch=any` package is the single packaged source for Lithos installer
configuration and custom modules. Package-local top-level symlinks point into
the canonical `installer/calamares/` tree; `scripts/repo-build.sh` already uses
`cp -RL` while staging, so clean chroots receive regular files. The Makefile
explicitly allows only these config-package symlinks and validates that each
resolves inside `installer/calamares/`.

Installed paths:

| Source | Installed path |
|--------|----------------|
| `settings.conf` | `/usr/share/calamares/settings.conf` |
| `modules/users.conf` | `/usr/share/calamares/modules/users.conf` |
| `modules/removeuser.conf` | `/usr/share/calamares/modules/removeuser.conf` |
| `branding/lithos/branding.desc` | `/usr/share/calamares/branding/lithos/branding.desc` |
| Branding artwork path aliases | `/usr/share/calamares/branding/lithos/lithos-{icon-32,icon-256,wallpaper-1920x1080}.png` symlinks are owned by `lithos-branding`; the config package owns only `branding.desc` |
| `modules/lithos_installer/*.py` | `/usr/lib/lithos-calamares/lithos_installer/` |
| `lithos_postinstall.py`, `lithos_verify.py` | `/usr/lib/lithos-calamares/` |
| CLI symlinks | `/usr/bin/lithos-postinstall`, `/usr/bin/lithos-verify` |
| `modules/lithos_postinstall/{main.py,module.desc}` | `/usr/lib/calamares/modules/lithos_postinstall/` |
| `modules/lithos_verify/{main.py,module.desc}` | `/usr/lib/calamares/modules/lithos_verify/` |

The package depends on `lithos-calamares`, `lithos-branding`, `python`,
`pacman`, `firewalld`, `rsync`, and `squashfs-tools`. Bootloader and filesystem
tools are opt-in dependencies because the selected stack depends on firmware
and user choices.

The Calamares image symlinks are owned by `lithos-branding`, not by the config
package. This keeps each link and its binary target in the same package archive
so archive-level `namcap` symlink validation resolves them; the config package
still depends on `lithos-branding` and owns the Calamares descriptor that
references those paths.

No live-only file is packaged: there is no live sudoers drop-in, live user
credential, `pacman-init` unit, tmpfs keyring mount, archiso hook, or live SDDM
hint in this package.

## 6. CI and local package-smoke policy

`scripts/package-smoke.sh` now accepts repeatable `--skip PACKAGE` arguments and
passes the remaining package names explicitly to `scripts/repo-build.sh`.

The minimal Arch CI package-smoke job runs:

```bash
scripts/package-smoke.sh --skip lithos-calamares
```

This keeps the required CI smoke focused on the lightweight packages and the
sign/stage/publish-preflight machinery. The minimal CI container does not
install the large Qt6/KF6/KPMcore C++ build dependency stack, and
`package-smoke.sh` uses `repo-build.sh --local --nodeps`, which does not install
missing build dependencies.

The heavy package is not ignored by the repository: its authoritative gate is
the clean-chroot build on the Arch signing host. On a fully populated Arch
workstation, `scripts/package-smoke.sh` without `--skip` can be used after the
build dependencies are installed, but the clean chroot remains the dependency
and packaging authority.

## 7. Exact clean-chroot and publication commands

On the Arch signing host, install the host-side tooling:

```bash
sudo pacman -S --needed base-devel devtools namcap gnupg git
```

From the repository root on the Phase 2B-1 branch, validate metadata first:

```bash
make check
make test-unit
make check-packages
scripts/repo-build.sh --dry-run
```

For the release build, export the signing key **before** the clean-chroot
build. Do not run an unsigned full build first and then repeat the signed
build: that compiles the large C++ Calamares package twice. An unsigned build
is useful only as a separate compile check.

If `build/repo/x86_64` already contains the nine current published archives,
back it up and remove the obsolete `lithos-branding-0.2.0-2` archive before
staging. The in-tree branding change is `0.2.0-3`; leaving the old archive in
the publication directory causes a stale-orphan/DB consistency failure:

```bash
if [[ -d build/repo/x86_64 ]]; then
    rm -rf build/repo/x86_64.bak
    cp -a build/repo/x86_64 build/repo/x86_64.bak
    rm -f build/repo/x86_64/lithos-branding-0.2.0-2-any.pkg.tar.zst{,.sig}
fi

# If the signing key is outside ~/.gnupg, export GNUPGHOME as well.
export LITHOS_GPG_KEY=A47983A166F45DCE40B4F1023275A3B627D50F47

# Existing repo contains the other eight current packages: build only the
# changed branding package and the two new Calamares packages. repo-build
# injects the freshly built branding/calamares archives into the config chroot.
scripts/repo-build.sh --clean-chroot \
    lithos-branding lithos-calamares lithos-calamares-config
```

If `build/repo/x86_64` is empty or does not contain the current other eight
packages, build the complete set instead:

```bash
scripts/repo-build.sh --clean-chroot
```

The config package's clean-chroot build needs the freshly built
`lithos-calamares` and `lithos-branding` archives for `-I` injection; the
three-package command above handles that within one ordered invocation.

After the build, inspect archive-level findings:

```bash
namcap packages/lithos-calamares/PKGBUILD
namcap build/repo/x86_64/lithos-calamares-3.3.14-1-x86_64.pkg.tar.zst
namcap packages/lithos-calamares-config/PKGBUILD
namcap build/repo/x86_64/lithos-calamares-config-0.2.0-1-any.pkg.tar.zst
namcap build/repo/x86_64/lithos-branding-0.2.0-3-any.pkg.tar.zst
```

Stage explicit regular files (package archives, their detached signatures, and
the flat DB/files metadata) and run publication preflight:

```bash
rm -rf build/publish
mkdir -p build/publish
cp -L build/repo/x86_64/*.pkg.tar.zst \
      build/repo/x86_64/*.pkg.tar.zst.sig \
      build/repo/x86_64/lithos.db \
      build/repo/x86_64/lithos.db.sig \
      build/repo/x86_64/lithos.files \
      build/repo/x86_64/lithos.files.sig \
      build/publish/
scripts/repo-publish-check.sh \
    --repo-dir build/publish \
    --gpg-key "$LITHOS_GPG_KEY"
```

The staged directory should contain the current eleven archives (eight
unchanged Phase 1C packages, `lithos-branding 0.2.0-3`, and the two new
Calamares packages) plus the refreshed database/files metadata and signatures.
Upload the three changed/new package archives (`lithos-branding 0.2.0-3`,
`lithos-calamares`, `lithos-calamares-config`) and the refreshed
`lithos.db`/`lithos.files` plus signatures in the established safe order;
delete obsolete GitHub Release assets only after the new metadata verifies.

Only after clean-chroot builds, archive `namcap`, publication preflight, and
signature verification pass should Phase 2B-2 add the packages to
`iso/packages.x86_64.minimal`/`iso/packages.x86_64`, wire the launcher, rebuild
the ISO, and run QEMU BIOS/UEFI install tests.

## 8. Clean-chroot/namcap validation record and remaining work

An unsigned targeted clean-chroot run of
`scripts/repo-build.sh --clean-chroot lithos-branding lithos-calamares lithos-calamares-config`
succeeded on 2027-01-02 (the release secret key was absent from that user's
GnuPG home, so signing was intentionally omitted). It compiled Calamares
successfully and produced `lithos-calamares-3.3.14-1-x86_64.pkg.tar.zst`,
`lithos-calamares-config-0.2.0-1-any.pkg.tar.zst`, and
`lithos-branding-0.2.0-3-any.pkg.tar.zst`. The default configuration also
produced a separate 42 MiB `lithos-calamares-debug` archive; the PKGBUILD now
sets `options=('!debug')` for the flat GitHub Releases repository.

Archive-level `namcap` found four errors in that first build:

- `lithos-calamares`: missing `hicolor-icon-theme` for its hicolor icon
  hierarchy. Fixed by adding it to `depends`.
- `lithos-calamares-config`: three absolute branding symlinks were reported
  dangling because archive-level `namcap` does not install dependency packages.
  Fixed by moving those three symlinks into `lithos-branding`, whose archive
  contains both links and target files. A local rebuild of the two `any`
  packages then reported **no `namcap` errors**.

Remaining `namcap` warnings were reviewed as expected for this packaging
shape: `libcalamares` is provided through Calamares' module runtime path,
`lithos_installer` is loaded from the package's configured Python path, and
`toml` is imported only by the optional `greetd` code path (Lithos uses SDDM).
"Uninstalled dependency"/"may not be needed" library warnings are standalone
archive-analysis warnings; the clean-chroot configure/link step validates the
actual build dependencies.

A post-fix unsigned targeted clean-chroot rebuild from commit `a8ffa5c`
completed successfully on 2027-01-02 (22:45 local). It produced exactly the
three new/changed archives (`lithos-calamares 3.3.14-1`,
`lithos-calamares-config 0.2.0-1`, and `lithos-branding 0.2.0-3`), did not
produce the debug archive, and archive-level `namcap` reported no `E:`
findings. Those archives are still unsigned and must not be published. The
final release step is either a signed clean rebuild in the maintainer's
release environment or a reviewed sign-only/repository-metadata procedure for
the already verified archives, followed by publication preflight.

Remaining Phase 2B-2 work:

- Final signed clean-chroot rebuild of `lithos-branding`, `lithos-calamares`,
  and `lithos-calamares-config` from the updated commit, followed by archive
  `namcap` and publication preflight.
- Independent UID-bearing verification of the upstream `.asc` and decision on
  adding it to `source=()`/`validpgpkeys`.
- Signing and publication of `lithos-calamares`,
  `lithos-calamares-config`, and the rebuilt `lithos-branding 0.2.0-3` to the
  GitHub Releases `repo-x86_64` repository, with refreshed DB/files metadata.
- Phase 2B-2: add packages to ISO lists, configure the live launcher/polkit,
  add the missing execution-stage configs (notably `unpackfs` and the custom
  module layout inputs), rebuild minimal/full ISOs, and run QEMU install
  smoke tests.
- End-to-end verification of partition, unpackfs, users, removeuser,
  postinstall, verify, bootloader, and reboot flows.
