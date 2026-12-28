#!/usr/bin/env python3
"""Lithos Package Manager (lithpkg).

A small, honest front-end for the package tools that ship with Lithos:

* Native Arch Linux packages through pacman
* Flatpak applications through flatpak

Unsupported package formats (deb, rpm, lpk, snap) are rejected with a clear
message. They are never silently converted or faked.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

__version__ = "1.0.0"
__author__ = "Lithos Project"

ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
SIZE_RE = re.compile(r"([0-9]+(?:\.[0-9]+)?)\s*([KMGTP]?i?B)", re.IGNORECASE)
SIZE_UNITS = {
    "B": 1,
    "KIB": 1024,
    "MIB": 1024**2,
    "GIB": 1024**3,
    "TIB": 1024**4,
    "PIB": 1024**5,
    "KB": 1000,
    "MB": 1000**2,
    "GB": 1000**3,
    "TB": 1000**4,
}


class LithpkgError(Exception):
    """Base error for lithpkg failures."""


class PackageNotFoundError(LithpkgError):
    """Raised when a requested package cannot be found."""


@dataclass
class Package:
    name: str
    version: str = ""
    format: str = "pacman"
    description: str = ""
    repository: str = ""
    installed: bool = False
    size: int = 0


def _clean(text: str) -> str:
    return ANSI_ESCAPE_RE.sub("", text)


def _run(cmd: Sequence[str], capture: bool = True) -> subprocess.CompletedProcess:
    """Run a command without raising on a non-zero exit status."""
    try:
        if capture:
            return subprocess.run(
                list(cmd),
                text=True,
                errors="replace",
                capture_output=True,
                check=False,
            )
        return subprocess.run(list(cmd), check=False)
    except FileNotFoundError as exc:
        raise LithpkgError(f"Required command not found: {cmd[0]}") from exc
    except OSError as exc:
        raise LithpkgError(f"Could not run '{cmd[0]}': {exc}") from exc


def _privileged(cmd: Sequence[str]) -> list[str]:
    """Return a command prefixed with sudo when not running as root."""
    if os.geteuid() == 0:
        return list(cmd)
    sudo = shutil.which("sudo")
    if sudo is None:
        raise LithpkgError(
            "This operation needs root privileges, but 'sudo' is not installed. "
            "Run it as root instead."
        )
    return [sudo, *cmd]


def _validate_names(names: Iterable[str]) -> list[str]:
    result = [name for name in names if name]
    if not result:
        raise LithpkgError("No package name given.")
    for name in result:
        if name.startswith("-") or any(ch.isspace() for ch in name):
            raise LithpkgError(f"Invalid package name: {name!r}")
    return result


def parse_size(value: str) -> int:
    """Parse a pacman-style size string (e.g. '12.50 MiB') into bytes."""
    match = SIZE_RE.search(value)
    if not match:
        return 0
    amount = float(match.group(1))
    unit = match.group(2).upper()
    return int(amount * SIZE_UNITS.get(unit, 0))


def format_size(size: int) -> str:
    if size <= 0:
        return "unknown"
    value = float(size)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if value < 1024 or unit == "TiB":
            if unit == "B":
                return f"{int(value)} B"
            return f"{value:.2f} {unit}"
        value /= 1024
    return "unknown"


def _parse_key_values(text: str) -> dict[str, str]:
    info: dict[str, str] = {}
    last_key: str | None = None
    for line in text.splitlines():
        if line.startswith((" ", "\t")) and last_key:
            if line.strip():
                info[last_key] = f"{info[last_key]} {line.strip()}".strip()
            continue
        if ":" in line:
            key, value = line.split(":", 1)
            key = key.strip()
            info[key] = value.strip()
            last_key = key
        else:
            last_key = None
    return info


class Pacman:
    """Thin wrapper around pacman."""

    def __init__(self) -> None:
        self.binary = "pacman"

    def _require_pacman(self) -> None:
        if shutil.which(self.binary) is None:
            raise LithpkgError("pacman is not installed or not in PATH.")

    def is_installed(self, name: str) -> bool:
        self._require_pacman()
        result = _run([self.binary, "-Q", name])
        return result.returncode == 0

    def install(self, names: Iterable[str], force: bool = False) -> None:
        self._require_pacman()
        packages = _validate_names(names)
        _reject_unsupported_targets(packages)
        cmd = ["pacman", "-S", "--needed", "--noconfirm"]
        if force:
            cmd.extend(["--overwrite", "*"])
        cmd.extend(packages)
        result = _run(_privileged(cmd), capture=False)
        if result.returncode != 0:
            raise LithpkgError(
                f"pacman failed to install package(s): {', '.join(packages)}"
            )

    def remove(self, names: Iterable[str]) -> None:
        self._require_pacman()
        packages = _validate_names(names)
        missing = [name for name in packages if not self.is_installed(name)]
        if missing:
            raise PackageNotFoundError(
                f"Package(s) not installed: {', '.join(missing)}"
            )
        result = _run(
            _privileged(["pacman", "-Rns", "--noconfirm", *packages]),
            capture=False,
        )
        if result.returncode != 0:
            raise LithpkgError(
                f"pacman failed to remove package(s): {', '.join(packages)}"
            )

    def update(self) -> None:
        self._require_pacman()
        result = _run(_privileged(["pacman", "-Sy", "--noconfirm"]), capture=False)
        if result.returncode != 0:
            raise LithpkgError("pacman failed to update the package databases.")

    def upgrade(self) -> None:
        self._require_pacman()
        result = _run(_privileged(["pacman", "-Syu", "--noconfirm"]), capture=False)
        if result.returncode != 0:
            raise LithpkgError("pacman failed to upgrade the system.")

    def search(self, query: str) -> list[Package]:
        self._require_pacman()
        result = _run(["pacman", "-Ss", query])
        if result.returncode not in (0, 1):
            stderr = _clean(result.stderr).strip()
            raise LithpkgError(f"pacman search failed: {stderr or 'unknown error'}")
        packages: list[Package] = []
        current: Package | None = None
        for raw_line in result.stdout.splitlines():
            line = _clean(raw_line).rstrip()
            if not line:
                continue
            if not line[0].isspace():
                parts = line.split()
                if len(parts) < 2 or "/" not in parts[0]:
                    continue
                repository, name = parts[0].split("/", 1)
                installed = "[installed" in line
                current = Package(
                    name=name,
                    version=parts[1],
                    format="pacman",
                    repository=repository,
                    installed=installed,
                )
                packages.append(current)
            elif current is not None:
                description = line.strip()
                if description:
                    if current.description:
                        current.description += " " + description
                    else:
                        current.description = description
        return packages

    def info(self, name: str) -> Package | None:
        self._require_pacman()
        _validate_names([name])
        result = _run(["pacman", "-Si", name])
        installed = False
        if result.returncode != 0:
            result = _run(["pacman", "-Qi", name])
            if result.returncode != 0:
                return None
            installed = True
        info = _parse_key_values(_clean(result.stdout))
        if not info:
            return None
        if not installed:
            installed = self.is_installed(name)
        size = parse_size(info.get("Installed Size", "")) or parse_size(
            info.get("Download Size", "")
        )
        return Package(
            name=info.get("Name", name),
            version=info.get("Version", ""),
            format="pacman",
            description=info.get("Description", ""),
            repository=info.get("Repository", "local" if installed else ""),
            installed=installed,
            size=size,
        )

    def orphans(self) -> list[str]:
        self._require_pacman()
        result = _run(["pacman", "-Qdtq"])
        if result.returncode not in (0, 1):
            return []
        return [line.strip() for line in result.stdout.splitlines() if line.strip()]

    def clean(self) -> None:
        self._require_pacman()
        result = _run(_privileged(["pacman", "-Sc", "--noconfirm"]), capture=False)
        if result.returncode != 0:
            raise LithpkgError("pacman failed to clean the package cache.")

    def dependency_issues(self) -> list[str]:
        self._require_pacman()
        result = _run(["pacman", "-Dk"])
        if result.returncode == 0:
            return []
        text = _clean(result.stdout + "\n" + result.stderr).strip()
        return [line.strip() for line in text.splitlines() if line.strip()] or [
            "pacman -Dk reported dependency problems"
        ]


class Flatpak:
    """Wrapper around Flatpak for desktop applications."""

    def __init__(self) -> None:
        self.binary = "flatpak"

    def available(self) -> bool:
        return shutil.which(self.binary) is not None

    def _require(self) -> None:
        if not self.available():
            raise LithpkgError(
                "Flatpak is not installed. Install it with: sudo pacman -S flatpak"
            )

    def install(self, refs: Iterable[str]) -> None:
        self._require()
        packages = _validate_names(refs)
        _reject_unsupported_targets(packages)
        for ref in packages:
            result = _run(
                _privileged(
                    [
                        "flatpak",
                        "install",
                        "--system",
                        "--noninteractive",
                        "-y",
                        "flathub",
                        ref,
                    ]
                ),
                capture=False,
            )
            if result.returncode != 0:
                raise LithpkgError(f"Flatpak failed to install: {ref}")

    def remove(self, refs: Iterable[str]) -> None:
        self._require()
        packages = _validate_names(refs)
        _reject_unsupported_targets(packages)
        for ref in packages:
            result = _run(
                _privileged(
                    [
                        "flatpak",
                        "uninstall",
                        "--system",
                        "--noninteractive",
                        "-y",
                        ref,
                    ]
                ),
                capture=False,
            )
            if result.returncode != 0:
                raise LithpkgError(f"Flatpak failed to uninstall: {ref}")

    def update(self) -> bool:
        self._require()
        remotes = _run(["flatpak", "remotes"])
        if remotes.returncode != 0 or not remotes.stdout.strip():
            return False
        result = _run(
            _privileged(["flatpak", "update", "--system", "--noninteractive", "-y"]),
            capture=False,
        )
        return result.returncode == 0

    def search(self, query: str) -> list[Package]:
        if not self.available():
            return []
        result = _run(
            [
                "flatpak",
                "search",
                "--columns=name,application,version,description",
                query,
            ]
        )
        if result.returncode != 0:
            return []
        packages: list[Package] = []
        for raw_line in _clean(result.stdout).splitlines():
            line = raw_line.strip()
            if not line:
                continue
            fields = line.split("\t")
            if len(fields) < 2:
                fields = [
                    part.strip() for part in re.split(r"\s{2,}", line) if part.strip()
                ]
            if len(fields) < 2:
                continue
            display_name = fields[0].strip()
            app_id = fields[1].strip()
            if not app_id or app_id.lower() == "application" or app_id.startswith("-"):
                continue
            version = fields[2].strip() if len(fields) > 2 else ""
            description = fields[3].strip() if len(fields) > 3 else ""
            if (
                display_name
                and description
                and display_name.lower() not in description.lower()
            ):
                description = f"{display_name} — {description}"
            elif display_name and not description:
                description = display_name
            packages.append(
                Package(
                    name=app_id,
                    version=version,
                    format="flatpak",
                    description=description,
                )
            )
        return packages

    def info(self, ref: str) -> Package | None:
        if not self.available():
            return None
        result = _run(["flatpak", "info", ref])
        if result.returncode != 0:
            return None
        info = _parse_key_values(_clean(result.stdout))
        if not info:
            return None
        name = info.get("ID", info.get("Ref", ref))
        return Package(
            name=name,
            version=info.get("Version", ""),
            format="flatpak",
            description=info.get("Name", "Flatpak application"),
            installed=True,
        )


class Lithpkg:
    """Main package manager facade."""

    VERSION = __version__

    def __init__(self) -> None:
        self.pacman = Pacman()
        self.flatpak = Flatpak()

    def install(self, packages: Iterable[str], force: bool = False) -> None:
        self.pacman.install(packages, force=force)

    def remove(self, packages: Iterable[str]) -> None:
        self.pacman.remove(packages)

    def update(self) -> None:
        self.pacman.update()
        if self.flatpak.available() and not self.flatpak.update():
            print(
                "Note: Flatpak metadata was not updated (no remote or update failed).",
                file=sys.stderr,
            )

    def upgrade(self) -> None:
        self.pacman.upgrade()
        if self.flatpak.available() and not self.flatpak.update():
            print(
                "Note: Flatpak applications were not updated (no remote or update failed).",
                file=sys.stderr,
            )

    def search(self, query: str) -> list[Package]:
        results = self.pacman.search(query)
        if self.flatpak.available():
            results.extend(self.flatpak.search(query))
        return results

    def info(self, package: str) -> Package | None:
        pkg = self.pacman.info(package)
        if pkg is not None:
            return pkg
        return self.flatpak.info(package)

    def orphans(self) -> list[str]:
        return self.pacman.orphans()

    def clean(self) -> None:
        self.pacman.clean()

    def doctor(self) -> list[str]:
        """Run real system health checks and return a list of issues."""
        issues: list[str] = []

        if os.geteuid() != 0 and shutil.which("sudo") is None:
            issues.append("sudo is not installed; privileged operations will not work.")

        if shutil.which("pacman") is None:
            issues.append("pacman is not installed or not in PATH.")
            return issues

        config = Path("/etc/pacman.conf")
        if not config.is_file():
            issues.append("/etc/pacman.conf is missing.")

        mirrorlist = Path("/etc/pacman.d/mirrorlist")
        try:
            mirror_text = mirrorlist.read_text(errors="replace")
        except OSError:
            mirror_text = ""
        active_mirrors = [
            line
            for line in mirror_text.splitlines()
            if line.strip().startswith("Server =")
        ]
        if not active_mirrors:
            issues.append("/etc/pacman.d/mirrorlist has no active Server entries.")

        sync_dir = Path("/var/lib/pacman/sync")
        if not sync_dir.is_dir() or not any(sync_dir.glob("*.db")):
            issues.append(
                "Pacman sync databases are not initialized; run 'lithpkg update'."
            )

        lock_file = Path("/var/lib/pacman/db.lck")
        if lock_file.exists():
            issues.append(
                "Pacman database lock exists (/var/lib/pacman/db.lck); "
                "remove it only if no pacman process is running."
            )

        issues.extend(self.pacman.dependency_issues())

        orphans = self.orphans()
        if orphans:
            shown = ", ".join(orphans[:10])
            more = f" (+{len(orphans) - 10} more)" if len(orphans) > 10 else ""
            issues.append(f"Orphaned packages: {shown}{more}")

        disk_target = Path("/var/cache/pacman/pkg")
        while not disk_target.exists() and disk_target != disk_target.parent:
            disk_target = disk_target.parent
        try:
            free = shutil.disk_usage(disk_target).free
            if free < 512 * 1024 * 1024:
                issues.append(
                    f"Low disk space on {disk_target} ({format_size(free)} free)."
                )
        except OSError:
            pass

        return issues


UNSUPPORTED_FORMATS = {
    "deb": (
        "Debian (.deb) packages are not supported by Lithos. "
        "Use a native Arch package or Flatpak, or convert the .deb manually "
        "with debtap before installing it with pacman."
    ),
    "rpm": (
        "RPM (.rpm) packages are not supported by Lithos. "
        "Use a native Arch package or Flatpak, or extract/convert the .rpm "
        "manually with rpmextract before installing it."
    ),
    "lpk": (
        "The LPK package format is not implemented. "
        "Use a native Arch package or Flatpak instead."
    ),
    "snap": (
        "Snap is not supported by Lithos and snapd is not installed. "
        "Use a native Arch package or Flatpak instead."
    ),
}

UNSUPPORTED_SUFFIXES = (
    (".deb", "deb"),
    (".rpm", "rpm"),
    (".lpk", "lpk"),
    (".snap", "snap"),
)
LOCAL_PACKAGE_RE = re.compile(
    r"\.pkg\.tar(?:\.(?:xz|gz|zst|bz2|lz4|lrz|z))?$", re.IGNORECASE
)


def _reject_unsupported_targets(targets: Iterable[str]) -> None:
    """Reject package formats that Lithos cannot install."""
    for target in targets:
        lower = target.lower()
        for suffix, fmt in UNSUPPORTED_SUFFIXES:
            if lower.endswith(suffix):
                raise LithpkgError(UNSUPPORTED_FORMATS[fmt])
        if LOCAL_PACKAGE_RE.search(target):
            raise LithpkgError(
                "Local Arch package files are installed directly with pacman: "
                f"sudo pacman -U {target}"
            )


def print_package(pkg: Package) -> None:
    state = "installed" if pkg.installed else "available"
    print(f"Name:        {pkg.name}")
    print(f"Version:     {pkg.version or 'unknown'}")
    print(f"Format:      {pkg.format}")
    if pkg.repository:
        print(f"Repository:  {pkg.repository}")
    print(f"Status:      {state}")
    print(f"Size:        {format_size(pkg.size)}")
    print(f"Description: {pkg.description or 'No description available.'}")


def handle_flatpak(args: list[str]) -> int:
    flatpak = Flatpak()
    actions = {"install", "remove", "uninstall", "search", "info"}
    if args and args[0].lower() in actions:
        action = args[0].lower()
        targets = args[1:]
    else:
        action = "install"
        targets = args
    if not targets:
        raise LithpkgError("No Flatpak application ID or search term given.")

    if action == "install":
        flatpak.install(targets)
    elif action in {"remove", "uninstall"}:
        flatpak.remove(targets)
    elif action == "search":
        results = flatpak.search(" ".join(targets))
        if not results:
            print("No matching Flatpak applications found.")
        for pkg in results:
            print(f"[flatpak] {pkg.name} {pkg.version}")
            if pkg.description:
                print(f"    {pkg.description}")
    elif action == "info":
        pkg = flatpak.info(targets[0])
        if pkg is None:
            print(f"Flatpak application {targets[0]!r} not found.", file=sys.stderr)
            return 1
        print_package(pkg)
    return 0


def reject_format(fmt: str) -> int:
    key = fmt.lower().removeprefix(".")
    message = UNSUPPORTED_FORMATS.get(
        key,
        f"Unsupported package format: {fmt}",
    )
    raise LithpkgError(message)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lithpkg",
        description=(
            "Lithos Package Manager — pacman and Flatpak wrapper for Lithos Linux"
        ),
        epilog=(
            "Examples:\n"
            "  lithpkg install neovim\n"
            "  lithpkg search browser\n"
            "  lithpkg info firefox\n"
            "  lithpkg flatpak install org.mozilla.firefox\n"
            "  lithpkg doctor"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    subparsers = parser.add_subparsers(dest="command")

    install = subparsers.add_parser(
        "install", help="Install native Arch packages with pacman"
    )
    install.add_argument("packages", nargs="+", help="Package name(s) to install")
    install.add_argument(
        "-f",
        "--force",
        action="store_true",
        help="Pass --overwrite '*' to pacman (use with care)",
    )

    remove = subparsers.add_parser(
        "remove", help="Remove installed Arch packages with pacman"
    )
    remove.add_argument("packages", nargs="+", help="Package name(s) to remove")

    subparsers.add_parser("update", help="Refresh package databases")
    subparsers.add_parser("upgrade", help="Upgrade installed packages")

    search = subparsers.add_parser(
        "search", help="Search pacman repositories and Flatpak"
    )
    search.add_argument("query", help="Search term")

    info = subparsers.add_parser(
        "info", help="Show information about a package or Flatpak app"
    )
    info.add_argument("package", help="Package name or Flatpak app ID")

    flatpak = subparsers.add_parser(
        "flatpak",
        help="Manage Flatpak applications",
        description=(
            "Manage Flatpak applications (system installation, Flathub).\n"
            "Subcommands: install, remove, search, info"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    flatpak.add_argument(
        "args",
        nargs=argparse.REMAINDER,
        help="install <ref> | remove <ref> | search <term> | info <ref>",
    )

    subparsers.add_parser("doctor", help="Check package manager and system health")
    subparsers.add_parser("orphans", help="List orphaned packages")
    subparsers.add_parser("clean", help="Clean the pacman package cache")

    for fmt in ("deb", "rpm", "lpk", "snap"):
        p = subparsers.add_parser(
            fmt,
            help=f"Unsupported format ({fmt}) — explains the supported alternatives",
        )
        p.add_argument("args", nargs=argparse.REMAINDER)
        p.set_defaults(unsupported_format=fmt)

    bridge = subparsers.add_parser(
        "bridge",
        help="Dispatch a package to pacman or Flatpak, or explain unsupported formats",
    )
    bridge.add_argument(
        "format", choices=["pacman", "flatpak", "deb", "rpm", "lpk", "snap"]
    )
    bridge.add_argument("package", nargs="+")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.command:
        parser.print_help()
        return 1

    manager = Lithpkg()

    try:
        if getattr(args, "unsupported_format", None):
            return reject_format(args.unsupported_format)

        if args.command == "install":
            manager.install(args.packages, force=args.force)
            print("Installation complete.")

        elif args.command == "remove":
            manager.remove(args.packages)
            print("Removal complete.")

        elif args.command == "update":
            manager.update()
            print("Package databases updated.")

        elif args.command == "upgrade":
            manager.upgrade()
            print("System upgrade complete.")

        elif args.command == "search":
            results = manager.search(args.query)
            if not results:
                print(f"No packages found matching {args.query!r}.")
                return 1
            for pkg in results:
                state = " [installed]" if pkg.installed else ""
                print(f"[{pkg.format}] {pkg.name} {pkg.version}{state}")
                if pkg.description:
                    print(f"    {pkg.description}")

        elif args.command == "info":
            pkg = manager.info(args.package)
            if pkg is None:
                print(f"Package {args.package!r} not found.", file=sys.stderr)
                return 1
            print_package(pkg)

        elif args.command == "flatpak":
            return handle_flatpak(args.args)

        elif args.command == "doctor":
            issues = manager.doctor()
            if not issues:
                print("System is healthy.")
                return 0
            print("Issues found:")
            for issue in issues:
                print(f"  - {issue}")
            return 1

        elif args.command == "orphans":
            orphans = manager.orphans()
            if orphans:
                for pkg in orphans:
                    print(pkg)
            else:
                print("No orphaned packages found.")

        elif args.command == "clean":
            manager.clean()
            print("Package cache cleaned.")

        elif args.command == "bridge":
            fmt = args.format.lower()
            if fmt == "pacman":
                manager.install(args.package)
                print("Installation complete.")
            elif fmt == "flatpak":
                Flatpak().install(args.package)
            else:
                return reject_format(fmt)

        elif args.command in UNSUPPORTED_FORMATS:
            return reject_format(args.command)

        else:
            parser.print_help()
            return 1

        return 0

    except KeyboardInterrupt:
        print("\nOperation cancelled.", file=sys.stderr)
        return 130
    except LithpkgError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
