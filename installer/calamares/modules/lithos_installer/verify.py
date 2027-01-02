# SPDX-License-Identifier: GPL-3.0-only
"""Fail-closed post-install verifier for Lithos target root filesystems.

Every check operates on explicit paths under the mounted target root. The
verifier collects all failures, reports file paths clearly, and returns a
nonzero result for any failure (including checks that could not run).
"""

from __future__ import annotations

import os
import re
import stat
import sys
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from .accounts import normalize_selected_username
from .errors import InstallerError
from .firewall import validate_public_zone_xml
from .layout import (
    BTRFS_ATIME,
    BTRFS_COMPRESSION,
    BTRFS_SUBVOLUMES,
    Filesystem,
    StorageLayout,
    is_valid_device_source,
)

MACHINE_ID_RE = re.compile(r"^[0-9a-f]{32}$")
ALL_ZERO_MACHINE_ID = "0" * 32
KERNEL_VMLINUZ_RE = re.compile(r"^usr/lib/modules/[^/]+/vmlinuz$")
KERNEL_PACKAGE_CANDIDATES = (
    "/boot/initramfs-{name}.img",
    "/boot/EFI/Linux/arch-{name}.efi",
)
ALLOWED_FSTYPES = frozenset(
    {
        "btrfs",
        "ext4",
        "xfs",
        "vfat",
        "swap",
        "tmpfs",
        "proc",
        "sysfs",
        "devpts",
        "devtmpfs",
    }
)
PSEUDO_FSTYPES = frozenset({"tmpfs", "proc", "sysfs", "devpts", "devtmpfs", "swap"})


@dataclass(frozen=True)
class VerifyOptions:
    """Inputs for verifying a mounted target root."""

    target_root: Path
    live_machine_id: str | None = None
    live_root_hash: str | None = None
    layout: StorageLayout | None = None
    username: str | None = None
    ssh_server: bool = False
    live_ssh_public_keys: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "username", normalize_selected_username(self.username))


@dataclass(frozen=True)
class VerifyReport:
    """Collected verifier failures."""

    failures: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return not self.failures

    def format(self) -> str:
        if self.ok:
            return "lithos_verify: all post-install checks passed"
        lines = [
            f"lithos_verify: {len(self.failures)} failure(s) found:",
        ]
        lines.extend(f"  - {failure}" for failure in self.failures)
        return "\n".join(lines)


def _target_path(root: Path, absolute: str, *, follow_final: bool = True) -> Path:
    if not absolute.startswith("/"):
        raise ValueError(f"target path must be absolute: {absolute!r}")
    parts = Path(absolute.lstrip("/"))
    if any(part == ".." for part in parts.parts):
        raise ValueError(f"target path may not contain '..': {absolute!r}")
    path = root / parts
    root_resolved = root.resolve()
    try:
        parent_resolved = path.parent.resolve()
    except OSError as exc:
        raise ValueError(f"cannot resolve target path {absolute}: {exc}") from exc
    if not parent_resolved.is_relative_to(root_resolved):
        raise ValueError(f"target path escapes target root through symlink: {absolute}")
    if follow_final and path.is_symlink():
        try:
            resolved = path.resolve()
        except OSError as exc:
            raise ValueError(
                f"cannot resolve target symlink {absolute}: {exc}"
            ) from exc
        if not resolved.is_relative_to(root_resolved):
            raise ValueError(f"target symlink escapes target root: {absolute}")
    return path


def _resolve_target_symlink(root: Path, link: Path) -> Path | None:
    """Resolve a symlink using target-root semantics, or return None if it escapes."""

    try:
        raw_target = os.readlink(link)
    except OSError:
        return None
    if raw_target.startswith("/"):
        candidate = root / raw_target.lstrip("/")
    else:
        candidate = link.parent / raw_target
    root_norm = Path(os.path.normpath(str(root)))
    candidate_norm = Path(os.path.normpath(str(candidate)))
    if not candidate_norm.is_relative_to(root_norm):
        return None
    return candidate_norm


def _active_config_lines(text: str) -> list[tuple[int, str]]:
    result: list[tuple[int, str]] = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        stripped = raw.strip()
        if not stripped or stripped.startswith(("#", ";")):
            continue
        result.append((lineno, stripped))
    return result


def _split_colon_file(path: Path) -> list[list[str]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [line.split(":") for line in lines if line and not line.startswith("#")]


def _check_sudoers(root: Path) -> list[str]:
    failures: list[str] = []
    sudoers = _target_path(root, "/etc/sudoers")
    if sudoers.is_symlink() or not sudoers.is_file():
        failures.append("missing target /etc/sudoers")
    live_dropin = _target_path(root, "/etc/sudoers.d/lithos", follow_final=False)
    if os.path.lexists(live_dropin):
        failures.append("live sudoers drop-in /etc/sudoers.d/lithos is present")

    paths = [sudoers] if sudoers.is_file() and not sudoers.is_symlink() else []
    sudoers_dir = _target_path(root, "/etc/sudoers.d")
    if sudoers_dir.is_dir():
        for entry in sorted(sudoers_dir.iterdir()):
            if entry.is_symlink():
                failures.append(
                    f"sudoers drop-in /etc/sudoers.d/{entry.name} is a symlink"
                )
                continue
            if entry.is_file():
                paths.append(entry)
    elif sudoers_dir.exists():
        failures.append("/etc/sudoers.d exists but is not a directory")

    wheel_rule = False
    nopasswd_re = re.compile(r"\bNOPASSWD\b")
    wheel_re = re.compile(r"%wheel\s+ALL\s*=\s*\(\s*ALL(?::ALL)?\s*\)\s+ALL(?:\s|,|$)")
    for path in paths:
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            failures.append(f"cannot read sudoers file {path}: {exc}")
            continue
        rel = "/" + str(path.relative_to(root))
        for lineno, line in _active_config_lines(text):
            active = line.split("#", 1)[0].strip()
            if not active:
                continue
            if nopasswd_re.search(active):
                failures.append(f"{rel}:{lineno}: active NOPASSWD rule is forbidden")
            if wheel_re.search(active):
                wheel_rule = True
    if not wheel_rule:
        failures.append(
            "no active password-required %wheel ALL=(ALL:ALL) ALL sudo rule found"
        )
    return failures


def _check_accounts(
    root: Path,
    live_root_hash: str | None,
    selected_username: str | None,
) -> list[str]:
    failures: list[str] = []
    expected_fields = {
        "etc/passwd": 7,
        "etc/shadow": 9,
        "etc/group": 4,
        "etc/gshadow": 4,
    }
    parsed: dict[str, list[list[str]]] = {}
    for rel, field_count in expected_fields.items():
        path = _target_path(root, "/" + rel, follow_final=False)
        if path.is_symlink() or not path.is_file():
            failures.append(f"missing target /{rel}")
            continue
        try:
            entries = _split_colon_file(path)
        except (OSError, UnicodeDecodeError) as exc:
            failures.append(f"cannot read /{rel}: {exc}")
            continue
        bad = [entry for entry in entries if len(entry) != field_count]
        if bad:
            failures.append(
                f"/{rel} has {len(bad)} malformed line(s) with wrong field count"
            )
        if any(entry and entry[0] == "lithos" for entry in entries):
            failures.append(f"/{rel} still contains live user/group 'lithos'")
        if rel in {"etc/group", "etc/gshadow"}:
            for entry in entries:
                if len(entry) == 4 and "lithos" in entry[3].split(","):
                    failures.append(f"/{rel} still lists 'lithos' as a member")
        parsed[rel] = entries

    if os.path.lexists(_target_path(root, "/home/lithos", follow_final=False)):
        failures.append("live home directory /home/lithos is present")

    passwd_entries = parsed.get("etc/passwd")
    shadow_entries = parsed.get("etc/shadow")
    if passwd_entries is None or shadow_entries is None:
        return failures

    shadow_by_name = {entry[0]: entry[1] for entry in shadow_entries if len(entry) == 9}
    valid_users = 0
    login_shells = {
        "",
        "/bin/false",
        "/usr/bin/false",
        "/sbin/nologin",
        "/usr/sbin/nologin",
        "/usr/bin/nologin",
        "/bin/nologin",
    }
    for entry in passwd_entries:
        if len(entry) != 7:
            continue
        name, _password, uid_text, _gid, _gecos, home, shell = entry
        if name in {"root", "nobody"} or shell in login_shells:
            continue
        try:
            uid = int(uid_text)
        except ValueError:
            failures.append(f"/etc/passwd: non-numeric UID for user {name!r}")
            continue
        if uid < 1000 or uid >= 65534:
            continue
        if not home.startswith("/"):
            failures.append(f"/etc/passwd: user {name!r} has invalid home {home!r}")
            continue
        hash_value = shadow_by_name.get(name)
        if not hash_value or hash_value in {"!", "*", "!!"}:
            failures.append(
                f"/etc/shadow: user {name!r} lacks an active password entry"
            )
            continue
        valid_users += 1
    if valid_users == 0:
        failures.append("no valid user-created login account found in /etc/passwd")

    if selected_username is not None:
        selected_passwd = [
            entry
            for entry in passwd_entries
            if len(entry) == 7 and entry[0] == selected_username
        ]
        if not selected_passwd:
            failures.append(
                f"/etc/passwd: selected login account {selected_username!r} is missing"
            )
        elif len(selected_passwd) > 1:
            failures.append(
                f"/etc/passwd: selected login account {selected_username!r} is duplicated"
            )
        else:
            (
                _name,
                _password,
                uid_text,
                _gid,
                _gecos,
                home,
                shell,
            ) = selected_passwd[0]
            try:
                uid = int(uid_text)
            except ValueError:
                failures.append(
                    f"/etc/passwd: selected login account {selected_username!r} "
                    "has a non-numeric UID"
                )
            else:
                if not 1000 <= uid < 65534:
                    failures.append(
                        f"/etc/passwd: selected login account {selected_username!r} "
                        f"has out-of-range UID {uid}"
                    )
            if shell in login_shells:
                failures.append(
                    f"/etc/passwd: selected login account {selected_username!r} "
                    f"has non-login shell {shell!r}"
                )
            expected_home = f"/home/{selected_username}"
            if home != expected_home:
                failures.append(
                    f"/etc/passwd: selected login account {selected_username!r} "
                    f"has home {home!r}, expected {expected_home!r}"
                )
            else:
                home_path = _target_path(root, home, follow_final=False)
                if home_path.is_symlink() or not home_path.is_dir():
                    failures.append(
                        f"selected login home directory {home} is missing or invalid"
                    )

        selected_shadow = [
            entry
            for entry in shadow_entries
            if len(entry) == 9 and entry[0] == selected_username
        ]
        if not selected_shadow:
            failures.append(
                f"/etc/shadow: selected login account {selected_username!r} is missing"
            )
        elif len(selected_shadow) > 1:
            failures.append(
                f"/etc/shadow: selected login account {selected_username!r} is duplicated"
            )
        else:
            hash_value = selected_shadow[0][1]
            if not hash_value or hash_value in {"!", "*", "!!"}:
                failures.append(
                    f"/etc/shadow: selected login account {selected_username!r} "
                    "lacks an active password entry"
                )

        group_entries = parsed.get("etc/group")
        gshadow_entries = parsed.get("etc/gshadow")
        if group_entries is not None and gshadow_entries is not None:
            wheel_groups = [
                entry
                for entry in group_entries
                if len(entry) == 4 and entry[0] == "wheel"
            ]
            wheel_gshadows = [
                entry
                for entry in gshadow_entries
                if len(entry) == 4 and entry[0] == "wheel"
            ]
            if not wheel_groups:
                failures.append("/etc/group is missing the wheel group")
            elif len(wheel_groups) > 1:
                failures.append("/etc/group has duplicate wheel group entries")
            if not wheel_gshadows:
                failures.append("/etc/gshadow is missing the wheel group")
            elif len(wheel_gshadows) > 1:
                failures.append("/etc/gshadow has duplicate wheel group entries")

            group_members: set[str] | None = None
            gshadow_members: set[str] | None = None
            if len(wheel_groups) == 1:
                group_members = {
                    member for member in wheel_groups[0][3].split(",") if member
                }
                if selected_username not in group_members:
                    failures.append(
                        f"/etc/group: selected login account {selected_username!r} "
                        "is not a member of the wheel group"
                    )
            if len(wheel_gshadows) == 1:
                gshadow_members = {
                    member for member in wheel_gshadows[0][3].split(",") if member
                }
                if selected_username not in gshadow_members:
                    failures.append(
                        f"/etc/gshadow: selected login account {selected_username!r} "
                        "is not a member of the wheel group"
                    )
            if (
                group_members is not None
                and gshadow_members is not None
                and group_members != gshadow_members
            ):
                failures.append(
                    "/etc/group and /etc/gshadow disagree on wheel group members"
                )

    if "root" not in shadow_by_name:
        failures.append("/etc/shadow is missing the root account entry")
    else:
        root_hash = shadow_by_name["root"]
        if not root_hash:
            failures.append("/etc/shadow: root password hash is empty")
        elif not root_hash.startswith(("!", "*")) and not root_hash.startswith("$"):
            failures.append(
                "/etc/shadow: root password hash is neither locked nor a crypt hash"
            )
        if live_root_hash is not None and root_hash == live_root_hash:
            failures.append(
                "/etc/shadow: root password hash still equals the live ISO hash"
            )
    return failures


def _check_pacman_init(root: Path) -> list[str]:
    failures: list[str] = []
    systemd_dir = _target_path(root, "/etc/systemd/system")
    forbidden_names = {
        "pacman-init.service",
        "etc-pacman.d-gnupg.mount",
    }
    for name in sorted(forbidden_names):
        unit_path = _target_path(
            root, f"/etc/systemd/system/{name}", follow_final=False
        )
        if os.path.lexists(unit_path):
            failures.append(f"live unit /etc/systemd/system/{name} is present")
    if systemd_dir.is_dir():
        root_resolved = root.resolve()
        for current_dir, dirnames, filenames in os.walk(systemd_dir, followlinks=False):
            current = Path(current_dir)
            for entry_name in sorted(dirnames + filenames):
                path = current / entry_name
                try:
                    if not path.parent.resolve().is_relative_to(root_resolved):
                        failures.append(
                            "systemd unit tree escapes target root: "
                            f"/{path.relative_to(root)}"
                        )
                        continue
                except OSError:
                    failures.append(
                        f"cannot inspect systemd path /{path.relative_to(root)}"
                    )
                    continue
                if entry_name in forbidden_names:
                    if path.parent == systemd_dir:
                        continue
                    failures.append(
                        "live unit enablement link/reference remains: "
                        f"/{path.relative_to(root)}"
                    )
                elif path.is_symlink():
                    try:
                        target = os.readlink(path)
                    except OSError:
                        continue
                    if Path(target).name in forbidden_names:
                        failures.append(
                            "live unit enablement link remains: "
                            f"/{path.relative_to(root)}"
                        )

    gnupg = _target_path(root, "/etc/pacman.d/gnupg", follow_final=False)
    if gnupg.is_symlink() or not gnupg.is_dir():
        failures.append(
            "target /etc/pacman.d/gnupg is missing or not an initialized directory"
        )
    else:
        entries = list(gnupg.iterdir())
        pubrings = {"pubring.gpg", "pubring.kbx"}
        if not any(
            entry.name in pubrings and entry.is_file() and not entry.is_symlink()
            for entry in entries
        ):
            failures.append("target /etc/pacman.d/gnupg has no initialized pubring")
        trustdb = gnupg / "trustdb.gpg"
        if trustdb.is_symlink() or not trustdb.is_file():
            failures.append("target /etc/pacman.d/gnupg is missing trustdb.gpg")

    fstab = _target_path(root, "/etc/fstab")
    if fstab.is_file():
        try:
            for _lineno, line in _active_config_lines(
                fstab.read_text(encoding="utf-8")
            ):
                fields = line.split()
                if len(fields) >= 4 and fields[1] == "/etc/pacman.d/gnupg":
                    failures.append(
                        "/etc/fstab still mounts live tmpfs at /etc/pacman.d/gnupg"
                    )
        except (OSError, UnicodeDecodeError):
            pass
    return failures


def _check_sddm(root: Path) -> list[str]:
    failures: list[str] = []
    overlay = _target_path(
        root, "/usr/share/sddm/themes/lithos/theme.conf.user", follow_final=False
    )
    if os.path.lexists(overlay):
        failures.append(
            "live SDDM overlay /usr/share/sddm/themes/lithos/theme.conf.user is present"
        )

    candidates: list[Path] = []
    for rel in ("/etc/sddm.conf",):
        path = _target_path(root, rel)
        if path.is_file():
            candidates.append(path)
    conf_d = _target_path(root, "/etc/sddm.conf.d")
    if conf_d.is_dir():
        for entry in sorted(conf_d.iterdir()):
            if entry.is_symlink():
                failures.append(
                    f"SDDM config /etc/sddm.conf.d/{entry.name} is a symlink"
                )
                continue
            if entry.is_file():
                candidates.append(entry)
    theme_conf = _target_path(root, "/usr/share/sddm/themes/lithos/theme.conf")
    if theme_conf.is_file():
        candidates.append(theme_conf)

    live_hint_re = re.compile(r"^showLiveHint\s*=\s*true\s*$", re.IGNORECASE)
    autologin_user_re = re.compile(r"^(?:User|AutoLoginUser)\s*=\s*lithos\s*$")
    for path in candidates:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            failures.append(f"cannot read SDDM config {path}: {exc}")
            continue
        rel = "/" + str(path.relative_to(root))
        for lineno, line in _active_config_lines(text):
            stripped = line.split("#", 1)[0].split(";", 1)[0].strip()
            if not stripped:
                continue
            if stripped.startswith("[") and stripped.endswith("]"):
                continue
            if live_hint_re.fullmatch(stripped):
                failures.append(
                    f"{rel}:{lineno}: live SDDM credential hint showLiveHint=true"
                )
            if autologin_user_re.fullmatch(stripped):
                failures.append(
                    f"{rel}:{lineno}: live-user autologin references 'lithos'"
                )
    return failures


@dataclass(frozen=True)
class _PackageDatabase:
    packages: dict[str, frozenset[str]]
    error: str | None = None


def _read_package_database(root: Path) -> _PackageDatabase:
    local = _target_path(root, "/var/lib/pacman/local")
    if not local.is_dir():
        return _PackageDatabase({}, "target pacman local database is missing")
    packages: dict[str, frozenset[str]] = {}
    errors: list[str] = []
    for entry in sorted(local.iterdir()):
        if entry.is_symlink() or not entry.is_dir():
            errors.append(f"unsafe or non-directory pacman db entry {entry.name}")
            continue
        desc_path = entry / "desc"
        files_path = entry / "files"
        if desc_path.is_symlink() or (files_path.exists() and files_path.is_symlink()):
            errors.append(f"pacman db entry {entry.name} contains a symlink")
            continue
        try:
            desc_lines = desc_path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError) as exc:
            errors.append(f"cannot read pacman db entry {entry.name}/desc: {exc}")
            continue
        name: str | None = None
        in_name = False
        for line in desc_lines:
            if line == "%NAME%":
                in_name = True
                continue
            if in_name:
                name = line.strip()
                break
        if not name:
            errors.append(f"pacman db entry {entry.name}/desc lacks %NAME%")
            continue
        files: set[str] = set()
        if files_path.is_file():
            try:
                in_files = False
                for line in files_path.read_text(encoding="utf-8").splitlines():
                    if line == "%FILES%":
                        in_files = True
                        continue
                    if in_files:
                        if not line:
                            in_files = False
                            continue
                        files.add(line.lstrip("/"))
            except (OSError, UnicodeDecodeError) as exc:
                errors.append(f"cannot read pacman db entry {entry.name}/files: {exc}")
        packages[name] = frozenset(files)
    error = "; ".join(errors) if errors else None
    return _PackageDatabase(packages, error)


def _check_archiso_config(root: Path, layout: StorageLayout | None) -> list[str]:
    failures: list[str] = []
    main_conf = _target_path(root, "/etc/mkinitcpio.conf")
    if not main_conf.is_file():
        failures.append("missing target /etc/mkinitcpio.conf")
    config_paths: list[Path] = []
    if main_conf.is_file():
        config_paths.append(main_conf)
    for rel in ("/etc/mkinitcpio.conf.d", "/etc/mkinitcpio.d"):
        directory = _target_path(root, rel)
        if directory.is_dir():
            for entry in sorted(directory.iterdir()):
                if entry.is_symlink():
                    failures.append(
                        f"{rel}/{entry.name}: symlink in mkinitcpio config is forbidden"
                    )
                    continue
                if entry.is_file():
                    config_paths.append(entry)

    hooks: list[str] | None = None
    archiso_re = re.compile(r"\barchiso(?:_loop_mnt)?\b")
    hooks_re = re.compile(r"HOOKS\s*=\s*\(([^)]*)\)")
    for path in config_paths:
        rel = "/" + str(path.relative_to(root))
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            failures.append(f"cannot read mkinitcpio config {rel}: {exc}")
            continue
        for lineno, raw in enumerate(text.splitlines(), 1):
            if archiso_re.search(raw):
                failures.append(f"{rel}:{lineno}: archiso hook reference is forbidden")
        active_text = "\n".join(
            line for line in text.splitlines() if not line.lstrip().startswith("#")
        )
        for match in hooks_re.finditer(active_text):
            raw_hooks = match.group(1).replace('"', " ").replace("'", " ")
            tokens = [token for token in raw_hooks.split() if token]
            if tokens:
                hooks = tokens

    if hooks is None:
        failures.append("no active HOOKS=(...) found in target mkinitcpio config")
    else:
        hook_set = set(hooks)
        if "systemd" not in hook_set:
            failures.append("target mkinitcpio HOOKS must include the systemd hook")
        if "udev" in hook_set and "sd-encrypt" in hook_set:
            failures.append(
                "target mkinitcpio HOOKS pair udev with sd-encrypt; "
                "LUKS2 requires systemd + sd-encrypt"
            )
        if "encrypt" in hook_set and "systemd" in hook_set:
            failures.append(
                "target mkinitcpio HOOKS mix legacy encrypt with systemd hooks"
            )
        if layout is not None:
            if layout.encrypted:
                if "sd-encrypt" not in hook_set:
                    failures.append(
                        "encrypted install requires sd-encrypt in mkinitcpio HOOKS"
                    )
                if "udev" in hook_set:
                    failures.append("encrypted install must not use the udev hook")
            elif "sd-encrypt" in hook_set:
                failures.append(
                    "unencrypted target mkinitcpio HOOKS unexpectedly include "
                    "sd-encrypt"
                )
    return failures


def _check_archiso_package_and_kernels(root: Path, db: _PackageDatabase) -> list[str]:
    failures: list[str] = []
    if db.error:
        failures.append(db.error)
    if not db.packages and db.error is None:
        failures.append("target pacman local database has no installed packages")
    if "mkinitcpio-archiso" in db.packages:
        failures.append("target pacman database still contains mkinitcpio-archiso")

    kernels = sorted(
        name
        for name, files in db.packages.items()
        if any(KERNEL_VMLINUZ_RE.fullmatch(file) for file in files)
    )
    if not kernels and db.error is None:
        failures.append("no installed kernel package found in target pacman database")
    for kernel in kernels:
        candidates = [
            _target_path(root, pattern.format(name=kernel))
            for pattern in KERNEL_PACKAGE_CANDIDATES
        ]
        if not any(path.is_file() and path.stat().st_size > 0 for path in candidates):
            failures.append(
                f"missing non-empty initramfs image for kernel {kernel} "
                "(expected /boot/initramfs-{k}.img or /boot/EFI/Linux/arch-{k}.efi)"
            )
    return failures


def _check_machine_id(root: Path, live_machine_id: str | None) -> list[str]:
    failures: list[str] = []
    path = _target_path(root, "/etc/machine-id", follow_final=False)
    target_id: str | None = None
    if path.is_symlink() or not path.is_file():
        failures.append("missing target /etc/machine-id")
    else:
        try:
            # Disable universal-newline translation so CRLF is detected.
            with path.open(encoding="utf-8", newline="") as handle:
                text = handle.read()
        except (OSError, UnicodeDecodeError) as exc:
            failures.append(f"cannot read /etc/machine-id: {exc}")
        else:
            if "\r" in text:
                failures.append("/etc/machine-id contains carriage returns")
            body = text.removesuffix("\n")
            if "\n" in body:
                failures.append("/etc/machine-id must contain exactly one line")
            elif not MACHINE_ID_RE.fullmatch(body):
                failures.append(
                    "/etc/machine-id is not 32 lowercase hexadecimal characters"
                )
            elif body == ALL_ZERO_MACHINE_ID:
                failures.append("/etc/machine-id must not be all zeros")
            else:
                target_id = body
            if live_machine_id is not None and body == live_machine_id.strip():
                failures.append("/etc/machine-id equals the live ISO machine-id")

    dbus = _target_path(root, "/var/lib/dbus/machine-id", follow_final=False)
    if os.path.lexists(dbus):
        if dbus.is_symlink():
            resolved = _resolve_target_symlink(root, dbus)
            etc_machine_id = _target_path(root, "/etc/machine-id", follow_final=False)
            if resolved is None or resolved != etc_machine_id:
                failures.append(
                    "/var/lib/dbus/machine-id symlink does not point to target "
                    "/etc/machine-id"
                )
        elif not dbus.is_file():
            failures.append("/var/lib/dbus/machine-id exists but is not a file")
        else:
            try:
                dbus_text = dbus.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as exc:
                failures.append(f"cannot read /var/lib/dbus/machine-id: {exc}")
            else:
                dbus_id = dbus_text.removesuffix("\n")
                if target_id is not None and dbus_id != target_id:
                    failures.append(
                        "/var/lib/dbus/machine-id does not match /etc/machine-id"
                    )
                elif target_id is None and not MACHINE_ID_RE.fullmatch(dbus_id):
                    failures.append("/var/lib/dbus/machine-id is invalid")
    return failures


def _parse_pacman_conf(
    text: str,
) -> tuple[
    list[tuple[int, str]], dict[str, list[tuple[int, str]]], dict[str, list[str]]
]:
    global_siglevel: list[tuple[int, str]] = []
    repo_siglevel: dict[str, list[tuple[int, str]]] = {}
    repo_includes: dict[str, list[str]] = {}
    current = "options"
    for lineno, raw in enumerate(text.splitlines(), 1):
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        stripped = stripped.split("#", 1)[0].strip()
        if not stripped:
            continue
        if stripped.startswith("[") and stripped.endswith("]"):
            current = stripped[1:-1].strip()
            repo_siglevel.setdefault(current, [])
            repo_includes.setdefault(current, [])
            continue
        if "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        key = key.strip().lower()
        value = value.strip()
        if key == "siglevel":
            if current.lower() == "options":
                global_siglevel.append((lineno, value))
            else:
                repo_siglevel.setdefault(current, []).append((lineno, value))
        elif key == "include":
            repo_includes.setdefault(current, []).append(value)
    return global_siglevel, repo_siglevel, repo_includes


def _check_pacman_policy(root: Path) -> list[str]:
    failures: list[str] = []
    conf = _target_path(root, "/etc/pacman.conf", follow_final=False)
    if conf.is_symlink() or not conf.is_file():
        return ["missing target /etc/pacman.conf"]
    try:
        text = conf.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [f"cannot read /etc/pacman.conf: {exc}"]

    global_sig, repo_sig, repo_include = _parse_pacman_conf(text)
    forbidden_tokens = {"never", "optional", "trustall"}
    safe_global_found = False
    for lineno, value in global_sig:
        tokens = [token.lower() for token in value.split()]
        if forbidden_tokens.intersection(tokens):
            failures.append(
                f"/etc/pacman.conf:{lineno}: unsafe global SigLevel {value!r}"
            )
            continue
        if "required" in tokens and "databaseoptional" in tokens:
            safe_global_found = True
    if not safe_global_found:
        failures.append(
            "/etc/pacman.conf has no active SigLevel = Required DatabaseOptional"
        )
    if not global_sig:
        failures.append("/etc/pacman.conf has no active global SigLevel directive")

    allowed_repo_tokens = {
        "required",
        "databaseoptional",
        "packagerequired",
        "packagedatabaseoptional",
    }
    for repo, entries in repo_sig.items():
        for lineno, value in entries:
            tokens = {token.lower() for token in value.split()}
            if not tokens or not tokens <= allowed_repo_tokens:
                failures.append(
                    f"/etc/pacman.conf:{lineno}: repository [{repo}] relaxes or "
                    f"misconfigures SigLevel {value!r}"
                )

    lithos_includes = repo_include.get("lithos", [])
    if "lithos" not in repo_include:
        failures.append("/etc/pacman.conf is missing the [lithos] repository")
    elif not any("lithos-mirrorlist" in include for include in lithos_includes):
        failures.append(
            "/etc/pacman.conf [lithos] does not include /etc/pacman.d/lithos-mirrorlist"
        )

    mirrorlist = _target_path(
        root, "/etc/pacman.d/lithos-mirrorlist", follow_final=False
    )
    if mirrorlist.is_symlink() or not mirrorlist.is_file():
        failures.append("missing target /etc/pacman.d/lithos-mirrorlist")
    else:
        try:
            mirror_text = mirrorlist.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            failures.append(f"cannot read lithos-mirrorlist: {exc}")
        else:
            servers = [
                line.split("=", 1)[1].strip()
                for _lineno, line in _active_config_lines(mirror_text)
                if line.split("=", 1)[0].strip().lower() == "server" and "=" in line
            ]
            if not servers:
                failures.append("lithos-mirrorlist has no active Server entry")
            for server in servers:
                if not server.startswith("https://"):
                    failures.append(
                        f"lithos-mirrorlist has non-HTTPS Server entry {server!r}"
                    )

    pacman_d = _target_path(root, "/etc/pacman.d")
    if not pacman_d.is_dir():
        failures.append("missing target /etc/pacman.d directory")
    return failures


def _check_pacman_trustall(root: Path) -> list[str]:
    failures: list[str] = []
    conf = _target_path(root, "/etc/pacman.conf", follow_final=False)
    if conf.is_symlink() or not conf.is_file():
        return ["missing target /etc/pacman.conf"]
    pacman_d = _target_path(root, "/etc/pacman.d", follow_final=False)
    if pacman_d.is_symlink() or not pacman_d.is_dir():
        return ["missing target /etc/pacman.d directory"]
    trustall_re = re.compile(r"trustall", re.IGNORECASE)
    scan_paths: list[Path] = [conf]
    for current_dir, dirnames, filenames in os.walk(pacman_d, followlinks=False):
        current = Path(current_dir)
        if current == pacman_d and "gnupg" in dirnames:
            dirnames.remove("gnupg")
        for name in list(dirnames) + list(filenames):
            path = current / name
            if path.is_symlink():
                failures.append(
                    f"/{path.relative_to(root)}: symlink under /etc/pacman.d "
                    "is forbidden"
                )
                if name in dirnames:
                    dirnames.remove(name)
                continue
            if path.is_file():
                scan_paths.append(path)
    for path in scan_paths:
        rel = "/" + str(path.relative_to(root))
        try:
            content = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            failures.append(f"cannot scan {rel} for TrustAll: {exc}")
            continue
        if trustall_re.search(content):
            failures.append(f"{rel}: TrustAll directive/reference is forbidden")
    return failures


@dataclass(frozen=True)
class _FstabEntry:
    source: str
    target: str
    fstype: str
    options: str
    dump: int
    passno: int

    @property
    def option_tokens(self) -> set[str]:
        return {token for token in self.options.split(",") if token}


def _parse_fstab(
    root: Path,
) -> tuple[list[str], list[_FstabEntry], dict[str, _FstabEntry]]:
    failures: list[str] = []
    entries: list[_FstabEntry] = []
    by_target: dict[str, _FstabEntry] = {}
    path = _target_path(root, "/etc/fstab")
    if not path.is_file():
        return ["missing target /etc/fstab"], entries, by_target
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [f"cannot read /etc/fstab: {exc}"], entries, by_target
    for lineno, line in _active_config_lines(text):
        fields = line.split()
        if len(fields) != 6:
            failures.append(
                f"/etc/fstab:{lineno}: expected 6 fields, found {len(fields)}"
            )
            continue
        source, target, fstype, options, dump_text, passno_text = fields
        if fstype not in ALLOWED_FSTYPES:
            failures.append(f"/etc/fstab:{lineno}: unsupported fstype {fstype!r}")
        if not source or (
            fstype not in PSEUDO_FSTYPES and not is_valid_device_source(source)
        ):
            failures.append(f"/etc/fstab:{lineno}: invalid source {source!r}")
        if not (target.startswith("/") or target in {"swap", "none"}):
            failures.append(f"/etc/fstab:{lineno}: invalid mount point {target!r}")
        tokens = options.split(",")
        if not options or any(token == "" for token in tokens):
            failures.append(f"/etc/fstab:{lineno}: invalid mount options {options!r}")
        try:
            dump = int(dump_text)
            passno = int(passno_text)
        except ValueError:
            failures.append(f"/etc/fstab:{lineno}: dump/pass fields must be integers")
            continue
        if dump not in (0, 1) or passno not in (0, 1, 2):
            failures.append(
                f"/etc/fstab:{lineno}: invalid dump/pass values {dump}/{passno}"
            )
        entry = _FstabEntry(source, target, fstype, options, dump, passno)
        entries.append(entry)
        if target not in {"swap", "none"}:
            if target in by_target:
                failures.append(f"/etc/fstab:{lineno}: duplicate mount point {target}")
            else:
                by_target[target] = entry
    return failures, entries, by_target


def _parse_crypttab(root: Path) -> tuple[list[str], dict[str, list[str]]]:
    failures: list[str] = []
    entries: dict[str, list[str]] = {}
    path = _target_path(root, "/etc/crypttab")
    if not path.is_file():
        return ["missing target /etc/crypttab"], entries
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [f"cannot read /etc/crypttab: {exc}"], entries
    name_re = re.compile(r"^[A-Za-z0-9_.-]+$")
    for lineno, line in _active_config_lines(text):
        fields = line.split()
        if len(fields) not in (3, 4):
            failures.append(
                f"/etc/crypttab:{lineno}: expected 3 or 4 fields, found {len(fields)}"
            )
            continue
        name, device, keyfile = fields[:3]
        options = fields[3] if len(fields) == 4 else ""
        if not name_re.fullmatch(name):
            failures.append(f"/etc/crypttab:{lineno}: invalid mapping name {name!r}")
        elif name in entries:
            failures.append(f"/etc/crypttab:{lineno}: duplicate mapping {name!r}")
        if not is_valid_device_source(device):
            failures.append(f"/etc/crypttab:{lineno}: invalid device {device!r}")
        if not keyfile:
            failures.append(f"/etc/crypttab:{lineno}: empty keyfile field")
        if len(fields) == 4 and any(token == "" for token in options.split(",")):
            failures.append(f"/etc/crypttab:{lineno}: invalid options {options!r}")
        entries[name] = fields
    return failures, entries


def _check_fstab_crypttab(
    root: Path, layout: StorageLayout | None
) -> tuple[list[str], str | None]:
    failures, _entries, by_target = _parse_fstab(root)
    root_entry = by_target.get("/")
    detected_fs: str | None = None
    if root_entry is None:
        failures.append("/etc/fstab is missing a root (/) mount entry")
    else:
        if root_entry.fstype not in {Filesystem.BTRFS.value, Filesystem.EXT4.value}:
            failures.append(
                f"/etc/fstab root filesystem must be btrfs or ext4, got "
                f"{root_entry.fstype!r}"
            )
        else:
            detected_fs = root_entry.fstype
        if layout is not None:
            if root_entry.fstype != layout.filesystem.value:
                failures.append(
                    f"/etc/fstab root fstype {root_entry.fstype!r} does not match "
                    f"selected {layout.filesystem.value!r}"
                )
            if root_entry.source != layout.root_source:
                failures.append(
                    f"/etc/fstab root source {root_entry.source!r} does not match "
                    f"selected {layout.root_source!r}"
                )

    effective_fs = layout.filesystem.value if layout is not None else detected_fs
    if effective_fs == Filesystem.BTRFS.value:
        if layout is not None and layout.encrypted:
            expected_source = "/dev/mapper/cryptroot"
        elif layout is not None:
            expected_source = layout.root_source
        else:
            expected_source = root_entry.source if root_entry else None
        for subvolume, mountpoint in BTRFS_SUBVOLUMES:
            entry = by_target.get(mountpoint)
            if entry is None:
                failures.append(
                    f"/etc/fstab is missing Btrfs subvolume entry for {mountpoint}"
                )
                continue
            if entry.fstype != "btrfs":
                failures.append(
                    f"/etc/fstab {mountpoint} must be btrfs, got {entry.fstype!r}"
                )
            if layout is not None and entry.source != expected_source:
                failures.append(
                    f"/etc/fstab {mountpoint} source {entry.source!r} does not "
                    f"match root source {expected_source!r}"
                )
            tokens = entry.option_tokens
            subvol_tokens = [t for t in tokens if t.startswith("subvol=")]
            if subvol_tokens != [f"subvol={subvolume}"]:
                failures.append(
                    f"/etc/fstab {mountpoint} must use subvol={subvolume}, "
                    f"got options {entry.options!r}"
                )
            for required_option in (BTRFS_COMPRESSION, BTRFS_ATIME):
                if required_option not in tokens:
                    failures.append(
                        f"/etc/fstab {mountpoint} is missing {required_option!r}"
                    )
    elif effective_fs == Filesystem.EXT4.value:
        if root_entry is not None and root_entry.fstype == "ext4":
            if "subvol=" in root_entry.options:
                failures.append(
                    "/etc/fstab ext4 root entry unexpectedly contains subvol="
                )
            if layout is None and "noatime" not in root_entry.option_tokens:
                failures.append("/etc/fstab ext4 root is missing noatime")
        if layout is not None:
            for entry in _entries:
                if entry.fstype == "btrfs":
                    failures.append(
                        f"/etc/fstab has unexpected btrfs entry for {entry.target} "
                        "on an ext4 install"
                    )

    boot_entry = by_target.get("/boot")
    if boot_entry is None:
        failures.append("/etc/fstab is missing the /boot mount entry")
    else:
        expected_boot_fs = layout.boot_fstype if layout is not None else None
        if expected_boot_fs is not None and boot_entry.fstype != expected_boot_fs:
            failures.append(
                f"/etc/fstab /boot must be {expected_boot_fs}, got "
                f"{boot_entry.fstype!r}"
            )
        elif expected_boot_fs is None and boot_entry.fstype not in {"vfat", "ext4"}:
            failures.append(
                f"/etc/fstab /boot has invalid fstype {boot_entry.fstype!r}"
            )
        if layout is not None and boot_entry.source != layout.boot_source:
            failures.append(
                f"/etc/fstab /boot source {boot_entry.source!r} does not match "
                f"selected {layout.boot_source!r}"
            )

    crypt_failures, crypt_entries = _parse_crypttab(root)
    failures.extend(crypt_failures)
    if layout is not None:
        for expected in layout.crypttab_entries:
            actual = crypt_entries.get(expected.name)
            if actual is None:
                failures.append(
                    f"/etc/crypttab is missing expected mapping {expected.name!r}"
                )
                continue
            if actual[1] != expected.device or actual[2] != expected.keyfile:
                failures.append(
                    f"/etc/crypttab mapping {expected.name!r} does not match "
                    "the selected storage layout"
                )
            if len(actual) == 4:
                if actual[3] != expected.options:
                    failures.append(
                        f"/etc/crypttab mapping {expected.name!r} has options "
                        f"{actual[3]!r}, expected {expected.options!r}"
                    )
            elif expected.options:
                failures.append(
                    f"/etc/crypttab mapping {expected.name!r} lacks options "
                    f"{expected.options!r}"
                )
        if layout.luks_uuid is not None and "cryptroot" in crypt_entries:
            actual = crypt_entries["cryptroot"]
            if actual[1] not in {
                f"UUID={layout.luks_uuid}",
                f"UUID={layout.luks_uuid.upper()}",
            }:
                failures.append(
                    "/etc/crypttab cryptroot device does not match LUKS2 UUID"
                )
    return failures, effective_fs


def _required_cmdline_tokens(
    layout: StorageLayout | None,
    detected_fs: str | None,
) -> list[str]:
    if layout is not None:
        tokens = layout.kernel_cmdline().split()
        return [token for token in tokens if token not in {"quiet", "splash"}]
    tokens = []
    if detected_fs == Filesystem.BTRFS.value:
        tokens.append(f"rootflags=subvol=@{BTRFS_COMPRESSION},{BTRFS_ATIME}")
    tokens.append("rw")
    return tokens


def _check_bootloader(
    root: Path,
    layout: StorageLayout | None,
    detected_fs: str | None,
) -> list[str]:
    failures: list[str] = []
    required = _required_cmdline_tokens(layout, detected_fs)
    if layout is not None and layout.encrypted:
        assert layout.luks_uuid is not None
        required.extend(
            [
                f"rd.luks.name={layout.luks_uuid}=cryptroot",
                "root=/dev/mapper/cryptroot",
            ]
        )
    encrypted = layout.encrypted if layout is not None else False
    luks_re = re.compile(r"^rd\.luks\.name=[0-9a-fA-F-]{36}=cryptroot$")

    def validate_tokens(where: str, text: str) -> None:
        tokens = set(text.split())
        for token in required:
            if token not in tokens:
                failures.append(f"{where}: missing required cmdline token {token!r}")
        if encrypted:
            if not any(luks_re.fullmatch(token) for token in tokens):
                failures.append(f"{where}: missing rd.luks.name=<UUID>=cryptroot")
            if "root=/dev/mapper/cryptroot" not in tokens:
                failures.append(f"{where}: missing root=/dev/mapper/cryptroot")
        if detected_fs == Filesystem.BTRFS.value:
            if not any(
                token.startswith("rootflags=")
                and "subvol=@" in token.split("=", 1)[1].split(",")
                for token in tokens
            ):
                failures.append(f"{where}: missing rootflags=subvol=@")
        elif layout is None and "root=/dev/mapper/cryptroot" in tokens:
            failures.append(
                f"{where}: encrypted root=/dev/mapper/cryptroot used "
                "without storage layout verification"
            )

    bootloader = layout.bootloader.value if layout is not None else None
    if bootloader is None:
        if _target_path(root, "/boot/loader/loader.conf").is_file():
            bootloader = "systemd-boot"
        elif _target_path(root, "/etc/default/grub").is_file():
            bootloader = "grub"
        else:
            return ["no selected bootloader configuration found"]

    if bootloader == "systemd-boot":
        loader_conf = _target_path(root, "/boot/loader/loader.conf")
        if not loader_conf.is_file():
            failures.append("missing /boot/loader/loader.conf for systemd-boot")
        entries_dir = _target_path(root, "/boot/loader/entries")
        if not entries_dir.is_dir():
            failures.append("missing /boot/loader/entries for systemd-boot")
        else:
            entries = sorted(entries_dir.glob("*.conf"))
            if not entries:
                failures.append("no systemd-boot loader entries found")
            for entry in entries:
                try:
                    text = entry.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError) as exc:
                    failures.append(f"cannot read boot entry {entry}: {exc}")
                    continue
                rel = "/" + str(entry.relative_to(root))
                options_lines: list[str] = []
                has_kernel_ref = False
                for _lineno, line in _active_config_lines(text):
                    parts = line.split(None, 1)
                    if not parts:
                        continue
                    key = parts[0].lower()
                    value = parts[1].strip() if len(parts) > 1 else ""
                    if key in {"linux", "efi"}:
                        has_kernel_ref = True
                    if key in {"linux", "initrd", "efi"}:
                        paths = value.split()
                        if not paths:
                            failures.append(f"{rel}: missing path for {key!r}")
                        for raw_path in paths:
                            normalized = raw_path.replace("\\", "/").lstrip("/")
                            target_path = _target_path(root, "/boot/" + normalized)
                            if not target_path.is_file():
                                failures.append(
                                    f"{rel}: {key} path {raw_path!r} does not exist"
                                )
                    elif key == "options":
                        options_lines.append(value)
                if not has_kernel_ref:
                    failures.append(f"{rel}: missing linux/efi kernel reference")
                if not options_lines:
                    failures.append(f"{rel}: missing options cmdline")
                else:
                    validate_tokens(rel, " ".join(options_lines))
    elif bootloader == "grub":
        grub_default = _target_path(root, "/etc/default/grub")
        grub_cfg = _target_path(root, "/boot/grub/grub.cfg")
        if not grub_default.is_file():
            failures.append("missing /etc/default/grub for GRUB")
        if not grub_cfg.is_file() or grub_cfg.stat().st_size == 0:
            failures.append("missing or empty /boot/grub/grub.cfg for GRUB")
        else:
            try:
                grub_text = grub_cfg.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as exc:
                failures.append(f"cannot read /boot/grub/grub.cfg: {exc}")
            else:
                linux_lines = [
                    line
                    for _lineno, line in _active_config_lines(grub_text)
                    if line.split(None, 1)[0].lower()
                    in {"linux", "linuxefi", "linux16"}
                ]
                if not linux_lines:
                    failures.append(
                        "/boot/grub/grub.cfg has no active linux boot entry"
                    )
                else:
                    validate_tokens("/boot/grub/grub.cfg", " ".join(linux_lines))
        if grub_default.is_file():
            try:
                text = grub_default.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as exc:
                failures.append(f"cannot read /etc/default/grub: {exc}")
            else:
                cmdline_parts: list[str] = []
                for _lineno, line in _active_config_lines(text):
                    if "=" not in line:
                        continue
                    key, value = line.split("=", 1)
                    if key.strip() in {
                        "GRUB_CMDLINE_LINUX",
                        "GRUB_CMDLINE_LINUX_DEFAULT",
                    }:
                        value = value.strip()
                        if (
                            len(value) >= 2
                            and value[0] == value[-1]
                            and value[0]
                            in {
                                '"',
                                "'",
                            }
                        ):
                            value = value[1:-1]
                        cmdline_parts.append(value)
                if not cmdline_parts:
                    failures.append(
                        "/etc/default/grub has no GRUB_CMDLINE_LINUX settings"
                    )
                else:
                    validate_tokens("/etc/default/grub", " ".join(cmdline_parts))
    else:
        failures.append(f"unsupported bootloader selection {bootloader!r}")
    return failures


def _check_firewall(root: Path, db: _PackageDatabase, ssh_server: bool) -> list[str]:
    failures: list[str] = []
    if "firewalld" not in db.packages:
        failures.append("firewalld is not installed in target pacman database")

    link = _target_path(
        root,
        "/etc/systemd/system/multi-user.target.wants/firewalld.service",
        follow_final=False,
    )
    if not os.path.islink(link):
        failures.append(
            "missing firewalld.service enablement symlink in "
            "/etc/systemd/system/multi-user.target.wants"
        )
    else:
        target = os.readlink(link)
        if Path(target).name != "firewalld.service":
            failures.append(
                f"multi-user.target.wants/firewalld.service points to {target!r}"
            )
        else:
            if target.startswith("/"):
                unit_path = _target_path(root, target)
            else:
                unit_path = (link.parent / target).resolve()
                try:
                    unit_path.relative_to(root.resolve())
                except ValueError:
                    unit_path = Path("/nonexistent")
            if not unit_path.is_file():
                failures.append(
                    "enabled firewalld.service symlink target unit file is missing"
                )

    zone = _target_path(root, "/etc/firewalld/zones/public.xml")
    if not zone.is_file():
        failures.append(
            "missing target firewalld desktop zone /etc/firewalld/zones/public.xml"
        )
    else:
        try:
            content = zone.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            failures.append(f"cannot read firewalld public zone: {exc}")
        else:
            for failure in validate_public_zone_xml(content, allow_ssh=ssh_server):
                failures.append(f"/etc/firewalld/zones/public.xml: {failure}")
    return failures


def _check_live_state(root: Path, live_ssh_public_keys: tuple[str, ...]) -> list[str]:
    failures: list[str] = []
    nm_dir = _target_path(
        root, "/etc/NetworkManager/system-connections", follow_final=False
    )
    if nm_dir.is_symlink():
        failures.append("/etc/NetworkManager/system-connections is a symlink")
    elif nm_dir.exists():
        if not nm_dir.is_dir():
            failures.append("/etc/NetworkManager/system-connections is not a directory")
        else:
            leftovers = sorted(entry.name for entry in nm_dir.iterdir())
            if leftovers:
                failures.append(
                    "live NetworkManager connection profiles remain: "
                    + ", ".join(leftovers)
                )
    nm_state = _target_path(root, "/var/lib/NetworkManager", follow_final=False)
    if nm_state.is_symlink():
        failures.append("/var/lib/NetworkManager is a symlink")
    elif nm_state.is_dir() and any(nm_state.iterdir()):
        failures.append("live NetworkManager runtime state remains in /var/lib")
    if os.path.lexists(
        _target_path(root, "/var/lib/systemd/random-seed", follow_final=False)
    ):
        failures.append("copied live /var/lib/systemd/random-seed remains")

    history_paths = (
        "/root/.bash_history",
        "/root/.zsh_history",
        "/root/.python_history",
        "/root/.lesshst",
    )
    for rel in history_paths:
        if os.path.lexists(_target_path(root, rel, follow_final=False)):
            failures.append(f"live shell history file remains: {rel}")

    ssh_dir = _target_path(root, "/etc/ssh", follow_final=False)
    if ssh_dir.is_symlink():
        failures.append("/etc/ssh is a symlink")
    elif ssh_dir.is_dir():
        live_keys = {key.strip() for key in live_ssh_public_keys if key.strip()}
        for public_key in sorted(ssh_dir.glob("ssh_host_*_key.pub")):
            rel = "/" + str(public_key.relative_to(root))
            if public_key.is_symlink() or not public_key.is_file():
                failures.append(f"SSH host key {rel} is not a regular file")
                continue
            try:
                content = public_key.read_text(encoding="utf-8").strip()
            except (OSError, UnicodeDecodeError):
                content = ""
            if live_keys and content in live_keys:
                failures.append(f"SSH host key {rel} was copied from the live ISO")
        for private_key in sorted(ssh_dir.glob("ssh_host_*_key")):
            rel = "/" + str(private_key.relative_to(root))
            if private_key.is_symlink() or not private_key.is_file():
                failures.append(f"SSH host key {rel} is not a regular file")
                continue
            if private_key.stat().st_size == 0:
                failures.append(f"SSH host key {rel} is empty")
            mode = stat.S_IMODE(private_key.stat().st_mode)
            if mode & 0o077:
                failures.append(f"SSH host key {rel} permissions are too open")
            public_key = private_key.with_name(private_key.name + ".pub")
            if public_key.is_symlink() or not public_key.is_file():
                failures.append(f"SSH host key {rel} is missing its .pub pair")
    return failures


def _run_check(name: str, check, failures: list[str]) -> None:
    try:
        failures.extend(check())
    except Exception as exc:  # noqa: BLE001 - fail closed on any check exception
        failures.append(f"{name} check could not complete: {exc}")


def verify_target(options: VerifyOptions) -> VerifyReport:
    """Run every target invariant check and return all failures."""

    root = Path(options.target_root)
    if not root.is_dir():
        return VerifyReport((f"target root {root} is missing or not a directory",))
    try:
        if root.resolve() == Path("/"):
            return VerifyReport(("refusing to verify the live root filesystem",))
    except OSError as exc:
        return VerifyReport((f"cannot resolve target root {root}: {exc}",))
    failures: list[str] = []
    try:
        db = _read_package_database(root)
    except Exception as exc:  # noqa: BLE001 - fail closed on any check exception
        db = _PackageDatabase({}, f"target pacman local database check failed: {exc}")
    fstab_failures: list[str] = []
    detected_fs: list[str | None] = [None]
    try:
        fstab_failures, detected_fs[0] = _check_fstab_crypttab(root, options.layout)
    except Exception as exc:  # noqa: BLE001 - fail closed on any check exception
        fstab_failures = [f"fstab/crypttab check could not complete: {exc}"]

    checks = (
        ("sudoers", lambda: _check_sudoers(root)),
        (
            "accounts",
            lambda: _check_accounts(root, options.live_root_hash, options.username),
        ),
        ("pacman-init", lambda: _check_pacman_init(root)),
        ("sddm", lambda: _check_sddm(root)),
        ("archiso-hooks", lambda: _check_archiso_config(root, options.layout)),
        (
            "archiso-package/kernels",
            lambda: _check_archiso_package_and_kernels(root, db),
        ),
        ("machine-id", lambda: _check_machine_id(root, options.live_machine_id)),
        ("pacman-policy", lambda: _check_pacman_policy(root)),
        ("pacman-trustall", lambda: _check_pacman_trustall(root)),
        (
            "bootloader",
            lambda: _check_bootloader(
                root,
                options.layout,
                detected_fs[0],
            ),
        ),
        (
            "firewall",
            lambda: _check_firewall(root, db, options.ssh_server),
        ),
        (
            "live-state",
            lambda: _check_live_state(root, options.live_ssh_public_keys),
        ),
    )
    failures.extend(fstab_failures)
    for name, check in checks:
        _run_check(name, check, failures)
    return VerifyReport(tuple(failures))


def verify_main(argv: Iterable[str] | None = None) -> int:
    """Standalone CLI entry point for ``lithos_verify``."""

    import argparse

    from .layout import Bootloader, Firmware, normalize_uuid

    parser = argparse.ArgumentParser(
        prog="lithos_verify",
        description="Run fail-closed Lithos installed-target checks.",
    )
    parser.add_argument("--target", required=True, help="mounted target root")
    parser.add_argument("--live-machine-id")
    parser.add_argument("--live-root-hash")
    parser.add_argument("--username")
    parser.add_argument("--filesystem", choices=[item.value for item in Filesystem])
    parser.add_argument("--encrypted", action="store_true")
    parser.add_argument("--luks-uuid")
    parser.add_argument("--bootloader", choices=[item.value for item in Bootloader])
    parser.add_argument("--firmware", choices=[item.value for item in Firmware])
    parser.add_argument("--root-source")
    parser.add_argument("--boot-source")
    parser.add_argument("--ssh-server", action="store_true")
    parser.add_argument(
        "--live-ssh-public-key",
        action="append",
        default=[],
        help="live ISO SSH host public key content to reject if copied",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    layout: StorageLayout | None = None
    if (
        any(
            value is not None
            for value in (
                args.filesystem,
                args.bootloader,
                args.firmware,
                args.root_source,
                args.boot_source,
                args.luks_uuid,
            )
        )
        or args.encrypted
    ):
        if not all(
            (
                args.filesystem,
                args.bootloader,
                args.firmware,
                args.boot_source,
            )
        ):
            parser.error(
                "layout options require --filesystem, --bootloader, --firmware, "
                "and --boot-source"
            )
        try:
            layout = StorageLayout(
                filesystem=Filesystem(args.filesystem),
                bootloader=Bootloader(args.bootloader),
                firmware=Firmware(args.firmware),
                boot_source=args.boot_source,
                root_source=args.root_source,
                encrypted=args.encrypted,
                luks_uuid=(normalize_uuid(args.luks_uuid) if args.luks_uuid else None),
            )
        except (InstallerError, ValueError) as exc:
            parser.error(str(exc))

    try:
        options = VerifyOptions(
            target_root=Path(args.target),
            live_machine_id=args.live_machine_id,
            live_root_hash=args.live_root_hash,
            layout=layout,
            username=args.username,
            ssh_server=args.ssh_server,
            live_ssh_public_keys=tuple(args.live_ssh_public_key),
        )
    except (InstallerError, ValueError) as exc:
        parser.error(str(exc))
    report = verify_target(options)
    print(report.format(), file=sys.stderr if not report.ok else sys.stdout)
    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(verify_main())
