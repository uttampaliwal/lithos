# Lithos Engineering Standards

Practical, enforceable conventions for everything built in this repository.

---

## 1. PKGBUILD & Repository Standards (Phase 1+)

Every package in `packages/<pkgname>/`:
- Follows the Arch Linux [PKGBUILD guidelines](https://wiki.archlinux.org/title/PKGBUILD).
- Declares accurate `license=('GPL-3.0-only')` (or upstream SPDX license), `arch=('any')` or `('x86_64')`, complete `depends`/`makedepends`/`optdepends`, and `backup=()` for user-editable `/etc` files.
- Pins immutable sources (tagged releases, commit SHAs, or local repo sources) with verified `sha256sums` (never `SKIP` for remote downloads!).
- Builds cleanly in a **clean chroot** (`extra-x86_64-build` / `pkgctl build`).
- Passes `namcap PKGBUILD` and `namcap <pkg>.pkg.tar.zst` with zero critical errors.
- Includes `.SRCINFO` generated via `makepkg --printsrcinfo > .SRCINFO` if mirrored externally.
- Signed offline or via protected CI secret with `repo-add -s -v`.

**Naming conventions**:
- `lithos-branding`, `lithos-keyring`, `lithos-mirrorlist`, `lithos-hooks`, `lithos-settings`
- `lithos-sddm-theme`, `lithos-plymouth-theme`, `lithos-skel`
- `lithos-desktop-<flavour>` (meta-package + look-and-feel, e.g., `lithos-desktop-kde`)
- `lithos-calamares-config`, `lithos-welcome`, `lithos-doctor`, `lithos-hwdetect`
- `linux-lithos` + `linux-lithos-headers` (optional custom kernel)

---

## 2. Archiso & Live Overlay Standards

- Official Arch repos (`core`, `extra`, `multilib`) + signed `[lithos]` repo only.
- **No AUR packages** built or fetched during ISO creation.
- **HTTPS-only mirrors** in mirrorlists; never disable TLS verification.
- Keep package lists sorted/grouped logically with **accurate comments** and zero duplicates (`make check` enforces uniqueness).
- Every package added to `iso/packages.x86_64.minimal` needs a clear justification (keeps ISO small and fast on 8 GiB RAM machines).
- Every file under `iso/airootfs/` must have explicit permissions in `iso/profiledef.sh` if security-sensitive (`/etc/sudoers.d/*`, `/root`, executables, configs).
- Boot menus (`grub.cfg`, `loopback.cfg`, `syslinux.cfg`) must always include:
  - Normal boot
  - Basic graphics (`nomodeset`) fallback
  - Reboot & Power off
  - (Phase 5+) Persistence entry & Verify medium option

---

## 3. Shell Scripting (Bash)

```bash
#!/usr/bin/env bash
set -euo pipefail
```

- Always double-quote variable expansions (`"$var"`, `"${arr[@]}"`).
- Prefer `[[ ... ]]` over `[ ... ]`, `printf` over `echo` for formatted/untrusted text.
- Guard destructive commands (`rm -rf -- "$dir"`) against empty paths.
- Use `mktemp` + `trap cleanup EXIT` for temporary files.
- Never parse `ls` output; handle filenames with spaces safely.
- Pass `bash -n` and `shellcheck` (zero warnings for new scripts).

---

## 4. Python Standards (`lithpkg`, `lithos-doctor`, Installer Helpers)

- Target **Python 3.11+** (match current Arch `python`).
- Use `from __future__ import annotations`, dataclasses, and strict type hints on public functions.
- Prefer **stdlib** for core system tools so they work even in minimal rescue environments without pip/venv clutter.
- Never use `shell=True` with untrusted input; always pass argv lists to `subprocess.run`.
- Validate package names/paths strictly (reject leading `-`, whitespace, shell metacharacters).
- Never catch bare `except:` — handle specific exceptions and emit actionable error messages to `stderr`.
- Add unit tests under `tests/unit/` mocking `subprocess.run` and filesystem paths for every new feature/bugfix.

---

## 5. QML / KDE Plasma / Desktop Config Standards

- Target **Qt6 / Plasma 6** (`Theme-API=2.0`, `QtVersion=6` in SDDM `metadata.desktop`).
- Pass `qmllint` (run by `make check`).
- Validate every config file against its real parser:
  - `.json` → `python3 -m json.tool`
  - `.toml` → `python3 -c 'import tomllib, pathlib; ...'`
  - `.desktop` / `.ini` → `desktop-file-validate` (when installed)
- Test themes at **both** `1280x800` and `1920x1080` (and HiDPI scaling where applicable).
- **Do not** set desktop/toolkit env vars (`QT_QPA_PLATFORM`, `GDK_BACKEND`, `XDG_CURRENT_DESKTOP`) in `.bashrc` / `.zshrc`.
- **Do not** hardcode `lithos` username or absolute `/home/lithos` paths in shared skel dotfiles.

---

## 6. Calamares & Installer Standards (Phase 2+)

- Keep policy/cleanup/verification logic in stdlib-only modules under
  `installer/calamares/modules/lithos_installer/` with offline pytest coverage;
  Calamares job wrappers (`modules/lithos_*/main.py`) stay thin and fail closed.
- Validate installer YAML descriptors/configs (`settings.conf`, `users.conf`,
  `removeuser.conf`, `module.desc`, `branding.desc`) and run `ruff` over
  `installer/` as part of `make check`/CI.
- Keep `lithos` reserved for the live ISO login account; reject it (and
  invalid/non-selected usernames) in installer account validation and verify
  the selected account exists on the target.
- Always support dry-run / logging without silently ignoring command failures.
- Assert critical post-install invariants in automated QEMU tests:
  - Target `/etc/sudoers.d/` has **no** `NOPASSWD: ALL`.
  - Target `/etc/passwd` has **no** `lithos` live account, and the
    installer-selected login account exists exactly once with valid home/shell/password state.
  - Target `systemctl is-enabled pacman-init.service` is **not** enabled/present.
  - Target `/etc/pacman.conf` has `SigLevel = Required DatabaseOptional` and no `TrustAll`.
  - Target `/etc/machine-id` exists and is non-empty and unique from the live ISO.
  - Target SDDM config has no live-credential hint.
- Never silently wipe a disk outside the user-confirmed Calamares partitioning step.

---

## 7. Security & Logging Standards

- **Zero secrets in git**: no GPG private keys, Secure Boot private keys, SSH keys, API tokens, or real passwords.
- Diagnostic tools (`lithos-bugreport`) must **redact** Wi-Fi PSKs, tokens, SSH keys, private IPs (optional), and user-specific credentials before generating shareable archives.
- Document every intentional deviation (like live ISO `lithos:lithos`) in `SECURITY.md`.

---

## 8. Git, Versioning & Release Standards

- **Conventional Commits**:
  - `feat(installer): add Btrfs subvolume layout preset`
  - `fix(skel): make micro settings.json valid JSON`
  - `pkg(lithpkg): package v1.1.0 for [lithos] repo`
  - `docs(roadmap): mark Phase 0 bug fixes complete`
  - `chore(ci): add shellcheck and pytest jobs`
  - `build(iso): enable persistent cow_label entry`
- **Versioning**:
  - Packages: SemVer or upstream version + Arch `pkgrel` (`1.0.0-1`).
  - Distro/ISO releases: SemVer during Alpha starting at `0.2.0` (`0.2.0`, `0.3.0`, ..., `1.0.0`); migrate to CalVer later via a superseding ADR (ADR-0012). Keep distro version strings synchronized across `iso/profiledef.sh`, `Makefile`, `/usr/lib/os-release`, and UI/docs; tool versions such as `lithpkg` stay independent.
- **Release artifacts** (Phase 6+):
  - `lithos-<version>-x86_64.iso`
  - `lithos-<version>-x86_64.iso.sha256`
  - `lithos-<version>-x86_64.iso.sig` (detached GPG signature)
  - `lithos-<version>-x86_64.pkglist.txt` (exact package versions installed)
  - Release notes documenting known issues, checksums, and upgrade warnings

---

## 9. Documentation Standards

- Every doc must reflect **what actually exists today**. Label future plans clearly as *(Phase N)* or *(Planned)*.
- Use relative markdown links between repo docs and keep [docs/README.md](README.md) updated when adding/moving docs.
- Never check off (`[x]`) a roadmap item until verified by command/test/hardware evidence.
