# Calamares Packaging Plan (Phase 2A prerequisite)

**Decision (2026-12-29): document and pin the upstream Calamares build plan
now; do not add `packages/lithos-calamares` in Phase 2A.** Phase 2A adds the
canonical Calamares configuration, branding, custom Python job modules, and
offline-tested installer core under `installer/calamares/` without wiring the
live ISO or making an unvalidated package release. Phase 2B adds the
`lithos-calamares` and `lithos-calamares-config` PKGBUILDs and validates them
in clean chroots before any ISO wiring.

This document records the repository-availability check, the pinned upstream
source, build dependencies verified against the Arch repositories, the
maintenance burden, and the clean-chroot packaging gates that must pass before
`lithos-calamares` is published.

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
PKGBUILD built in a clean chroot, plus a config package sourced from
`installer/calamares/`.

## 2. Pinned upstream release

- **Project:** Calamares (`https://github.com/calamares/calamares`)
- **Pinned tag:** `v3.3.14` (released 2025-02-20)
- **Source archive:**
  `https://github.com/calamares/calamares/releases/download/v3.3.14/calamares-3.3.14.tar.gz`
- **Verified SHA-256:**
  `5547f80db067dea923ae693ba6bb88eb2b2eeac1da3ebec42fce453e31c290c0`
  (downloaded and checked on 2026-12-29; `sha256sum` matched the 4,820,523-byte
  release asset)
- **Detached signature:**
  `https://github.com/calamares/calamares/releases/download/v3.3.14/calamares-3.3.14.tar.gz.asc`
  (signed 2025-02-21 by Ed25519 subkey
  `6D98B995A1CA6CE4BB906518C7AA337DFA13881E`, a subkey of primary key
  `00ACD15E25A79FEE028B0EE57FEA3DA6169C77D6` (Adriaan de Groot); the release
  subkey is present in the keys.openpgp key material retrieved by fingerprint.
  A full GnuPG status verification could not be completed on this host because
  keys.openpgp returns the key without a user ID and GnuPG skips importing it.
  Before publishing the package, the Phase 2B packaging gate must verify the
  `.asc` signature with an independently obtained, UID-bearing public key and
  record the result.)

The extracted 3.3.14 tree declares `CMAKE_CXX_STANDARD 17` and
`cmake_minimum_required(VERSION 3.16)`. With Qt6, upstream requires Qt
`>= 6.5`, KDE Frameworks `>= 5.240`, and ECM `>= 5.240`.

## 3. Build dependencies verified in Arch repositories

The following package names were verified with `pacman -Si` on 2026-12-29.
This table separates CMake `find_package` requirements from optional module
dependencies; final `depends`/`makedepends` arrays in the future PKGBUILD must
be checked against the clean-chroot configure log and `namcap`, not copied
blindly from this table.

| Arch package | Role in Calamares 3.3.14 | Requirement |
|--------------|--------------------------|-------------|
| `cmake`, `ninja`, `pkgconf` | Configure, build, and find libraries | Required build tools |
| `extra-cmake-modules` | KF6 CMake macros (`ECM >= 5.240`) | Required build dependency |
| `yaml-cpp` | YAML config parser (`YAMLCPP >= 0.5.1`) | Required |
| `qt6-base` | Qt6 Core, Concurrent, DBus, Gui, Network, Widgets, Test | Required (`Qt >= 6.5`) |
| `qt6-svg` | Qt6 Svg module | Required |
| `qt6-tools` | Qt6 LinguistTools for translations | Required |
| `qt6-declarative` | Qt6 Quick and QuickWidgets for QML views (`WITH_QML=ON`) | Required build dependency; runtime if QML modules are used |
| `polkit-qt6` | `PolkitQt6-1` CMake package; required while `INSTALL_POLKIT=ON` | Required |
| `kcoreaddons` | KF6 CoreAddons (`>= 5.240`) | Required |
| `kcrash` | KCrash crash reporting (`BUILD_CRASH_REPORTING=ON`) | Optional upstream; include to keep crash reporting enabled |
| `python` | Python interpreter and development headers for Python job modules (`WITH_PYTHON=ON`) | Required build + runtime |
| `python-yaml`, `python-jsonschema` | Dependencies of upstream `ci/configvalidator.py` used for schema tests | Build/test only; not required at runtime |
| `gettext` | Translation message compilation for Python modules | Build dependency (warned if missing) |
| `kpmcore` | Partition module backend; also pulls `ki18n`, `kwidgetsaddons`, `polkit-qt6`, `smartmontools` | Required for the partition module/runtime |
| `appstream-qt` | Optional AppStream support in packagechooser | Optional module dependency |
| `parted` | Partition size checks in `welcome`/`welcomeq` | Optional module dependency |
| `libpwquality` | Password-quality checks in `users`/`usersq` | Optional module dependency |
| `icu` | Name-to-username transliteration in `users`/`usersq` | Optional module dependency |
| `squashfs-tools` | `unsquashfs` used by `unpackfs` for SquashFS payloads | Runtime dependency for Offline installs |
| `rsync` | `rsync` used by `unpackfs` to copy the pristine root filesystem | Runtime dependency for Offline installs |
| `smartmontools` | Smart status integration | Already pulled by `kpmcore` |

Notes verified from the 3.3.14 CMake and module sources:

- `python-pybind11` is **not** an Arch package dependency: Calamares bundles
  pybind11 under `3rdparty/pybind11` and uses it by default with
  `-DWITH_PYBIND11=ON`. `boost`/`boost-libs` (Boost.Python) are only needed if
  the build explicitly switches to `-DWITH_PYBIND11=OFF`.
- `libappstream-qt` and `qt6-network` are not standalone Arch packages;
  AppStream support comes from `appstream-qt` and Qt Network comes from
  `qt6-base`.
- `bison` and `flex` are not direct CMake requirements of Calamares 3.3.14;
  any transitive build requirements of `kpmcore`/`libpwquality` are supplied
  by the clean chroot.
- With `INSTALL_POLKIT=OFF`, the PolkitQt6 requirement is skipped, but the
  Phase 2B package should keep it enabled so the graphical elevation policy
  ships with Calamares.
- `WITH_QT6=ON` must be explicit: upstream still defaults `WITH_QT6` to OFF
  and only auto-upgrades when Qt5 is absent. Arch ships Qt6, so the PKGBUILD
  must pass `-DWITH_QT6=ON`.

## 4. Planned clean-chroot build (Phase 2B gate)

The future `packages/lithos-calamares/PKGBUILD` should pin the exact source
archive above (with the SHA-256 and signature verification workflow) and build
out of tree in a disposable clean chroot via `scripts/repo-build.sh`:

```bash
cmake -S . -B build -G Ninja \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_INSTALL_PREFIX=/usr \
  -DWITH_QT6=ON \
  -DWITH_QML=ON \
  -DWITH_PYTHON=ON \
  -DWITH_PYBIND11=ON \
  -DINSTALL_POLKIT=ON \
  -DBUILD_CRASH_REPORTING=ON \
  -DBUILD_TESTING=ON \
  -DBUILD_SCHEMA_TESTING=ON
cmake --build build
ctest --test-dir build --output-on-failure
DESTDIR="$pkgdir" cmake --install build
```

The config package (`packages/lithos-calamares-config`) must install the
canonical `installer/calamares/` tree (config, branding, custom modules, and
standalone CLIs) without hand-maintained duplicate copies. The existing
package build staging uses `cp -RL`; Phase 2B can add package-local relative
symlinks into `installer/calamares/` and extend `make check`'s symlink allowlist
explicitly, or stage the canonical tree once during package installation.

Before `lithos-calamares` is published:

1. Verify the `.asc` signature with an independently obtained public key and
   record the key fingerprint. Keep the pinned SHA-256 even after signature
   verification.
2. Run `extra-x86_64-build` (through `scripts/repo-build.sh`) for both new
   packages and record the clean-chroot configure/build/test output.
3. Run `namcap PKGBUILD` and `namcap` on the built archives; resolve runtime
   library dependencies reported for the linked Qt6/KF6/KPMcore stack, and
   confirm `kpmcore` is present so the upstream `partition` module is built
   rather than skipped.
4. Validate `installer/calamares/settings.conf`, `branding.desc`, and
   `module.desc` with the pinned release's schema validator, and run the
   offline installer tests.
5. Only after the packages pass publication preflight and are published to
   `[lithos]` should Phase 2B add them to `iso/packages.x86_64.*`, update the
   live launcher, and run QEMU BIOS/UEFI installer smoke tests. Note that
   `iso/packages.x86_64.minimal` currently lacks `firewalld`; the Offline
   payload/package-set work must add it before an Offline install can pass the
   post-install firewall gate.

## 5. Maintenance burden

Pinning and packaging upstream Calamares is a deliberate maintenance cost, not
a one-time build:

- Upstream Calamares has periodic 3.3.x bugfix/security releases; each bump
  requires updating the pinned tag/URL/SHA-256/signature, re-running the
  clean-chroot build and schema/module checks, and republishing both packages.
- Calamares links Qt6, KF6, `polkit-qt6`, `yaml-cpp`, `kpmcore`, and Python;
  rolling Arch soname and framework updates can require rebuilds even without
  an upstream Calamares release. The `[lithos]` repository must track those
  rebuilds for the live ISO package set to remain installable.
- The ABI options `WITH_QT6`, `WITH_PYTHON`, `WITH_PYBIND11`, and `WITH_QML`
  affect the libcalamares interface; any C++ module or custom Python job wrapper
  must be validated against the exact package build.
- Python job modules (`lithos_postinstall`, `lithos_verify`, and future
  modules) depend on the Calamares `libcalamares` API (`job.configuration`,
  `globalstorage.value("rootMountPoint")`, `utils.target_env_call`); upstream
  API changes require re-testing the wrappers. The Phase 2A wrappers are kept
  thin and delegate policy/cleanup/verification to stdlib-only modules under
  `installer/calamares/modules/lithos_installer/`, so most logic is testable
  without Calamares.
- The branding/configuration YAML schema is versioned; each package bump must
  validate `settings.conf`, `branding.desc`, and `module.desc` against the
  pinned release.

This is manageable for a single-distro repository: two small PKGBUILDs, a
pinned clean-chroot build/release checklist, and the existing `make check`
YAML/ruff/pytest gates. It is deferred to Phase 2B so Phase 2A can land the
testable installer foundation without an unbuilt package or ISO change.
