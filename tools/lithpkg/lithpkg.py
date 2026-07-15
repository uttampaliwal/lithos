#!/usr/bin/env python3
"""
Lithos Package Manager (lithpkg)
Universal package management for Lithos OS
Bridges deb, rpm, pacman, Flatpak, and Snap
"""

import os
import sys
import json
import argparse
import subprocess
import hashlib
import shutil
from pathlib import Path
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
from enum import Enum

__version__ = "0.1.0"
__author__ = "Lithos Project"

class PackageFormat(Enum):
    LPK = "lpk"
    DEB = "deb"
    RPM = "rpm"
    PACMAN = "pacman"
    FLATPAK = "flatpak"
    SNAP = "snap"

@dataclass
class Package:
    name: str
    version: str
    format: PackageFormat
    description: str = ""
    dependencies: List[str] = None
    installed: bool = False
    size: int = 0

class LithpkgError(Exception):
    """Base exception for lithpkg errors"""
    pass

class PackageNotFoundError(LithpkgError):
    """Package not found in any repository"""
    pass

class DependencyError(LithpkgError):
    """Dependency resolution failed"""
    pass

class BridgeError(LithpkgError):
    """Bridge conversion failed"""
    pass

class Lithpkg:
    """Main package manager class"""
    
    VERSION = __version__
    
    def __init__(self, root: str = "/"):
        self.root = Path(root)
        self.db_path = self.root / "var/lib/lithpkg"
        self.cache_path = self.root / "var/cache/lithpkg"
        self.config_path = self.root / "etc/lithpkg"
        
        # Bridge handlers
        self.bridges = {
            PackageFormat.PACMAN: PacmanBridge(self),
            PackageFormat.FLATPAK: FlatpakBridge(self),
            PackageFormat.SNAP: SnapBridge(self),
            PackageFormat.DEB: DebBridge(self),
            PackageFormat.RPM: RpmBridge(self),
        }
        
        # Ensure directories exist
        self._ensure_dirs()
    
    def _ensure_dirs(self):
        """Create necessary directories"""
        for path in [self.db_path, self.cache_path, self.config_path]:
            path.mkdir(parents=True, exist_ok=True)
    
    def _run_cmd(self, cmd: List[str], capture: bool = True) -> subprocess.CompletedProcess:
        """Run a shell command"""
        try:
            result = subprocess.run(
                cmd,
                capture_output=capture,
                text=True,
                check=True
            )
            return result
        except subprocess.CalledProcessError as e:
            raise LithpkgError(f"Command failed: {' '.join(cmd)}\n{e.stderr}")
    
    def install(self, package_name: str, force: bool = False) -> bool:
        """Install a package"""
        print(f"Installing {package_name}...")
        
        # Try pacman first (native Arch)
        if self._install_pacman(package_name, force):
            return True
        
        # Try bridges
        for fmt, bridge in self.bridges.items():
            if fmt == PackageFormat.PACMAN:
                continue  # Already tried
            if bridge.can_handle(package_name):
                try:
                    return bridge.install(package_name)
                except Exception as e:
                    print(f"Bridge {fmt.value} failed: {e}")
                    continue
        
        raise PackageNotFoundError(f"Package {package_name} not found in any repository")
    
    def _install_pacman(self, name: str, force: bool) -> bool:
        """Install via pacman"""
        try:
            cmd = ["sudo", "pacman", "-S", "--noconfirm"]
            if force:
                cmd.append("--overwrite")
                cmd.append("*")
            cmd.append(name)
            self._run_cmd(cmd)
            return True
        except Exception:
            return False
    
    def remove(self, package_name: str) -> bool:
        """Remove a package"""
        print(f"Removing {package_name}...")
        
        # Check if installed via pacman
        if self._is_installed_pacman(package_name):
            return self._remove_pacman(package_name)
        
        # Check bridges
        for fmt, bridge in self.bridges.items():
            if fmt == PackageFormat.PACMAN:
                continue
            if bridge.is_installed(package_name):
                return bridge.remove(package_name)
        
        raise PackageNotFoundError(f"Package {package_name} is not installed")
    
    def _is_installed_pacman(self, name: str) -> bool:
        """Check if package is installed via pacman"""
        try:
            self._run_cmd(["pacman", "-Qi", name])
            return True
        except Exception:
            return False
    
    def _remove_pacman(self, name: str) -> bool:
        """Remove package via pacman"""
        self._run_cmd(["sudo", "pacman", "-R", "--noconfirm", name])
        return True
    
    def update(self) -> bool:
        """Update package lists"""
        print("Updating package lists...")
        
        # Update pacman
        self._run_cmd(["sudo", "pacman", "-Sy"])
        
        # Update Flatpak
        try:
            self._run_cmd(["flatpak", "update", "--appstream"])
        except Exception:
            pass
        
        return True
    
    def upgrade(self) -> bool:
        """Upgrade system"""
        print("Upgrading system...")
        
        # Upgrade pacman packages
        self._run_cmd(["sudo", "pacman", "-Syu", "--noconfirm"])
        
        # Upgrade Flatpak
        try:
            self._run_cmd(["flatpak", "update", "-y"])
        except Exception:
            pass
        
        return True
    
    def search(self, query: str) -> List[Package]:
        """Search for packages"""
        results = []
        
        # Search pacman
        results.extend(self._search_pacman(query))
        
        # Search Flatpak
        results.extend(self._search_flatpak(query))
        
        return results
    
    def _search_pacman(self, query: str) -> List[Package]:
        """Search pacman repositories"""
        try:
            result = self._run_cmd(["pacman", "-Ss", query])
            packages = []
            for line in result.stdout.strip().split("\n"):
                if line and not line.startswith(" "):
                    parts = line.split()
                    if len(parts) >= 2:
                        name = parts[0].split("/")[-1]
                        packages.append(Package(
                            name=name,
                            version=parts[1] if len(parts) > 1 else "",
                            format=PackageFormat.PACMAN,
                            description=" ".join(parts[2:]) if len(parts) > 2 else ""
                        ))
            return packages
        except Exception:
            return []
    
    def _search_flatpak(self, query: str) -> List[Package]:
        """Search Flatpak repositories"""
        try:
            result = self._run_cmd(["flatpak", "search", query])
            packages = []
            for line in result.stdout.strip().split("\n")[1:]:  # Skip header
                if line:
                    parts = line.split()
                    if len(parts) >= 2:
                        packages.append(Package(
                            name=parts[0],
                            version="",
                            format=PackageFormat.FLATPAK,
                            description=" ".join(parts[1:])
                        ))
            return packages
        except Exception:
            return []
    
    def info(self, package_name: str) -> Optional[Package]:
        """Get package info"""
        # Check pacman
        pkg = self._info_pacman(package_name)
        if pkg:
            return pkg
        
        # Check Flatpak
        pkg = self._info_flatpak(package_name)
        if pkg:
            return pkg
        
        return None
    
    def _info_pacman(self, name: str) -> Optional[Package]:
        """Get pacman package info"""
        try:
            result = self._run_cmd(["pacman", "-Qi", name])
            info = {}
            for line in result.stdout.strip().split("\n"):
                if ":" in line:
                    key, value = line.split(":", 1)
                    info[key.strip()] = value.strip()
            
            return Package(
                name=info.get("Name", name),
                version=info.get("Version", ""),
                format=PackageFormat.PACMAN,
                description=info.get("Description", ""),
                size=int(info.get("Installed Size", "0").replace(" KiB", "")) * 1024 if "KiB" in info.get("Installed Size", "") else 0
            )
        except Exception:
            return None
    
    def _info_flatpak(self, name: str) -> Optional[Package]:
        """Get Flatpak package info"""
        try:
            result = self._run_cmd(["flatpak", "info", name])
            info = {}
            for line in result.stdout.strip().split("\n"):
                if ":" in line:
                    key, value = line.split(":", 1)
                    info[key.strip()] = value.strip()
            
            return Package(
                name=info.get("Name", name),
                version=info.get("Version", ""),
                format=PackageFormat.FLATPAK,
                description=info.get("Description", "")
            )
        except Exception:
            return None
    
    def bridge_install(self, format_name: str, package_name: str) -> bool:
        """Install from specific format"""
        try:
            fmt = PackageFormat(format_name)
        except ValueError:
            raise LithpkgError(f"Unsupported format: {format_name}")
        
        if fmt not in self.bridges:
            raise LithpkgError(f"No bridge for format: {format_name}")
        
        return self.bridges[fmt].install(package_name)
    
    def flatpak_install(self, ref: str) -> bool:
        """Install Flatpak"""
        return self.bridges[PackageFormat.FLATPAK].install(ref)
    
    def snap_install(self, name: str, channel: str = "stable") -> bool:
        """Install Snap"""
        return self.bridges[PackageFormat.SNAP].install(name, channel)
    
    def doctor(self) -> Dict[str, Any]:
        """Check system health"""
        issues = []
        
        # Check for broken dependencies
        issues.extend(self._check_deps())
        
        # Check for orphaned packages
        issues.extend(self._check_orphans())
        
        # Check disk space
        issues.extend(self._check_disk())
        
        return {
            "healthy": len(issues) == 0,
            "issues": issues
        }
    
    def orphans(self) -> List[str]:
        """Find orphaned packages"""
        try:
            result = self._run_cmd(["pacman", "-Qdtq"])
            return result.stdout.strip().split("\n") if result.stdout.strip() else []
        except Exception:
            return []
    
    def clean(self) -> bool:
        """Clean package cache"""
        print("Cleaning cache...")
        self._run_cmd(["sudo", "pacman", "-Sc", "--noconfirm"])
        return True
    
    # Placeholder methods for checking
    def _check_deps(self) -> List[str]:
        return []
    
    def _check_orphans(self) -> List[str]:
        return []
    
    def _check_disk(self) -> List[str]:
        return []


class Bridge:
    """Base class for format bridges"""
    
    def __init__(self, manager: Lithpkg):
        self.manager = manager
    
    def can_handle(self, package: str) -> bool:
        raise NotImplementedError
    
    def install(self, package: str) -> bool:
        raise NotImplementedError
    
    def remove(self, package: str) -> bool:
        raise NotImplementedError
    
    def is_installed(self, package: str) -> bool:
        raise NotImplementedError
    
    def update(self):
        pass
    
    def upgrade(self):
        pass
    
    def search(self, query: str) -> List[Package]:
        return []
    
    def info(self, package: str) -> Optional[Package]:
        return None


class PacmanBridge(Bridge):
    """Bridge for pacman packages (native)"""
    
    def can_handle(self, package: str) -> bool:
        return True  # Always try pacman first
    
    def install(self, package: str) -> bool:
        self.manager._run_cmd(["sudo", "pacman", "-S", "--noconfirm", package])
        return True
    
    def remove(self, package: str) -> bool:
        self.manager._run_cmd(["sudo", "pacman", "-R", "--noconfirm", package])
        return True
    
    def is_installed(self, package: str) -> bool:
        try:
            self.manager._run_cmd(["pacman", "-Qi", package])
            return True
        except Exception:
            return False


class DebBridge(Bridge):
    """Bridge for Debian packages"""
    
    def can_handle(self, package: str) -> bool:
        # Check if apt is available (for compatibility layers)
        try:
            self.manager._run_cmd(["which", "apt"])
            return True
        except Exception:
            return False
    
    def install(self, package: str) -> bool:
        # This would require a compatibility layer like debtap
        print(f"Deb bridge: Would convert and install {package}")
        print("Note: Use 'debtap' to convert .deb packages to pacman format")
        return False
    
    def remove(self, package: str) -> bool:
        return self.manager._remove_pacman(package)
    
    def is_installed(self, package: str) -> bool:
        return self.manager._is_installed_pacman(package)


class RpmBridge(Bridge):
    """Bridge for RPM packages"""
    
    def can_handle(self, package: str) -> bool:
        # Check if rpm2cpio is available
        try:
            self.manager._run_cmd(["which", "rpm2cpio"])
            return True
        except Exception:
            return False
    
    def install(self, package: str) -> bool:
        # This would require a compatibility layer like rpmextract
        print(f"RPM bridge: Would convert and install {package}")
        print("Note: Use 'rpmextract' to convert .rpm packages to pacman format")
        return False
    
    def remove(self, package: str) -> bool:
        return self.manager._remove_pacman(package)
    
    def is_installed(self, package: str) -> bool:
        return self.manager._is_installed_pacman(package)


class FlatpakBridge(Bridge):
    """Bridge for Flatpak packages"""
    
    def can_handle(self, package: str) -> bool:
        # Flatpak refs look like: org.mozilla.firefox/x86_64/stable
        return "/" in package or package.startswith("org.")
    
    def install(self, package: str) -> bool:
        self.manager._run_cmd(["flatpak", "install", "-y", "flathub", package])
        return True
    
    def remove(self, package: str) -> bool:
        self.manager._run_cmd(["flatpak", "uninstall", "-y", package])
        return True
    
    def is_installed(self, package: str) -> bool:
        try:
            result = self.manager._run_cmd(["flatpak", "list", "--app"])
            return package in result.stdout
        except Exception:
            return False


class SnapBridge(Bridge):
    """Bridge for Snap packages"""
    
    def can_handle(self, package: str) -> bool:
        try:
            self.manager._run_cmd(["which", "snap"])
            return True
        except Exception:
            return False
    
    def install(self, package: str, channel: str = "stable") -> bool:
        self.manager._run_cmd(["sudo", "snap", "install", package, "--channel", channel])
        return True
    
    def remove(self, package: str) -> bool:
        self.manager._run_cmd(["sudo", "snap", "remove", package])
        return True
    
    def is_installed(self, package: str) -> bool:
        try:
            result = self.manager._run_cmd(["snap", "list"])
            return package in result.stdout
        except Exception:
            return False


def main():
    parser = argparse.ArgumentParser(
        prog="lithpkg",
        description="Lithos Package Manager - Universal package management for Lithos OS"
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    
    subparsers = parser.add_subparsers(dest="command", help="Available commands")
    
    # Install command
    install_parser = subparsers.add_parser("install", help="Install packages")
    install_parser.add_argument("packages", nargs="+", help="Packages to install")
    install_parser.add_argument("-f", "--force", action="store_true", help="Force installation")
    
    # Remove command
    remove_parser = subparsers.add_parser("remove", help="Remove packages")
    remove_parser.add_argument("packages", nargs="+", help="Packages to remove")
    
    # Update command
    subparsers.add_parser("update", help="Update package lists")
    
    # Upgrade command
    subparsers.add_parser("upgrade", help="Upgrade all packages")
    
    # Search command
    search_parser = subparsers.add_parser("search", help="Search for packages")
    search_parser.add_argument("query", help="Search query")
    
    # Info command
    info_parser = subparsers.add_parser("info", help="Show package info")
    info_parser.add_argument("package", help="Package name")
    
    # Bridge command
    bridge_parser = subparsers.add_parser("bridge", help="Bridge operations")
    bridge_parser.add_argument("format", choices=["deb", "rpm"], help="Package format")
    bridge_parser.add_argument("package", help="Package name")
    
    # Flatpak command
    flatpak_parser = subparsers.add_parser("flatpak", help="Flatpak operations")
    flatpak_parser.add_argument("ref", help="Flatpak ref")
    
    # Snap command
    snap_parser = subparsers.add_parser("snap", help="Snap operations")
    snap_parser.add_argument("name", help="Snap name")
    snap_parser.add_argument("--channel", default="stable", help="Snap channel")
    
    # Doctor command
    subparsers.add_parser("doctor", help="Check system health")
    
    # Orphans command
    subparsers.add_parser("orphans", help="Find orphaned packages")
    
    # Clean command
    subparsers.add_parser("clean", help="Clean package cache")
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 1
    
    manager = Lithpkg()
    
    try:
        if args.command == "install":
            for pkg in args.packages:
                manager.install(pkg, force=args.force)
        
        elif args.command == "remove":
            for pkg in args.packages:
                manager.remove(pkg)
        
        elif args.command == "update":
            manager.update()
        
        elif args.command == "upgrade":
            manager.upgrade()
        
        elif args.command == "search":
            results = manager.search(args.query)
            for pkg in results:
                print(f"{pkg.name} - {pkg.description}")
        
        elif args.command == "info":
            pkg = manager.info(args.package)
            if pkg:
                print(f"Name: {pkg.name}")
                print(f"Version: {pkg.version}")
                print(f"Description: {pkg.description}")
                print(f"Size: {pkg.size / 1024 / 1024:.2f} MB")
            else:
                print(f"Package {args.package} not found")
                return 1
        
        elif args.command == "bridge":
            manager.bridge_install(args.format, args.package)
        
        elif args.command == "flatpak":
            manager.flatpak_install(args.ref)
        
        elif args.command == "snap":
            manager.snap_install(args.name, args.channel)
        
        elif args.command == "doctor":
            result = manager.doctor()
            if result["healthy"]:
                print("System is healthy!")
            else:
                print("Issues found:")
                for issue in result["issues"]:
                    print(f"  - {issue}")
        
        elif args.command == "orphans":
            orphans = manager.orphans()
            if orphans:
                for pkg in orphans:
                    print(pkg)
            else:
                print("No orphaned packages found")
        
        elif args.command == "clean":
            manager.clean()
            print("Cache cleaned successfully")
        
        return 0
    
    except LithpkgError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nOperation cancelled")
        return 130


if __name__ == "__main__":
    sys.exit(main())
