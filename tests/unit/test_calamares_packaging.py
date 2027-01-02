# SPDX-License-Identifier: GPL-3.0-only
"""Offline tests for Phase 2B-1 Calamares package source and installed layout."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
INSTALLER_DIR = REPO_ROOT / "installer" / "calamares"
CONFIG_PKG_DIR = REPO_ROOT / "packages" / "lithos-calamares-config"
CALAMARES_PKG_DIR = REPO_ROOT / "packages" / "lithos-calamares"
PACKAGE_SMOKE = REPO_ROOT / "scripts" / "package-smoke.sh"
CI_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "ci.yml"
MAKEFILE = REPO_ROOT / "Makefile"

PINNED_CALAMARES_VERSION = "3.3.14"
PINNED_CALAMARES_SHA256 = (
    "5547f80db067dea923ae693ba6bb88eb2b2eeac1da3ebec42fce453e31c290c0"
)
PINNED_CALAMARES_ASC_SHA256 = (
    "1dcf71c518ca9a08f62ad6c6532001c46a72505bac7452e52c567cbd3021a076"
)


def _srcinfo_entries(path: Path) -> dict[str, list[str]]:
    entries: dict[str, list[str]] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if " = " not in line:
            continue
        key, value = line.split(" = ", 1)
        entries.setdefault(key, []).append(value)
    return entries


def _clean_python_env() -> dict[str, str]:
    env = {key: value for key, value in os.environ.items() if key != "PYTHONPATH"}
    env["PATH"] = os.environ.get("PATH", "/usr/bin:/bin")
    return env


def test_calamares_pkgbuild_is_pinned_and_keeps_unverified_asc_out_of_source() -> None:
    srcinfo = _srcinfo_entries(CALAMARES_PKG_DIR / ".SRCINFO")
    pkgbuild = (CALAMARES_PKG_DIR / "PKGBUILD").read_text(encoding="utf-8")

    assert srcinfo["pkgbase"] == ["lithos-calamares"]
    assert srcinfo["pkgver"] == [PINNED_CALAMARES_VERSION]
    expected_source = (
        "https://github.com/calamares/calamares/releases/download/"
        f"v{PINNED_CALAMARES_VERSION}/calamares-{PINNED_CALAMARES_VERSION}.tar.gz"
    )
    assert srcinfo["source"] == [expected_source]
    assert srcinfo["sha256sums"] == [PINNED_CALAMARES_SHA256]
    assert not any(value.endswith(".asc") for value in srcinfo.get("source", []))

    # The signature status must remain explicit until a UID-bearing key is
    # independently verified.
    assert PINNED_CALAMARES_ASC_SHA256 in pkgbuild
    assert "NO_PUBKEY C7AA337DFA13881E" in pkgbuild
    assert not any(line.startswith("validpgpkeys=") for line in pkgbuild.splitlines())

    for option in (
        "-DWITH_QT6=ON",
        "-DWITH_QML=ON",
        "-DWITH_PYTHON=ON",
        "-DWITH_PYBIND11=ON",
        "-DINSTALL_POLKIT=ON",
        "-DINSTALL_CONFIG=OFF",
        "-DBUILD_CRASH_REPORTING=ON",
        "-DBUILD_TESTING=OFF",
        "-DBUILD_SCHEMA_TESTING=OFF",
    ):
        assert option in pkgbuild

    assert "ci/configvalidator.py -x" in pkgbuild
    assert "src/modules/*/*.schema.yaml" in pkgbuild
    assert "src/modules/unpackfsc/unpackfsc.conf" in pkgbuild
    for dependency in (
        "qt6-base",
        "qt6-svg",
        "qt6-declarative",
        "kcoreaddons",
        "kcrash",
        "kpmcore",
        "yaml-cpp",
        "polkit-qt6",
        "hicolor-icon-theme",
        "python-yaml",
        "python-jsonschema",
    ):
        assert dependency in pkgbuild

    assert "options=('!debug')" in pkgbuild


def test_config_package_sources_are_verified_symlinks_into_canonical_tree() -> None:
    srcinfo = _srcinfo_entries(CONFIG_PKG_DIR / ".SRCINFO")
    sources = srcinfo["source"]
    checksums = srcinfo["sha256sums"]

    assert len(sources) == 18
    assert len(checksums) == len(sources)

    for name, expected_sum in zip(sources, checksums, strict=True):
        link = CONFIG_PKG_DIR / name
        assert link.is_symlink(), f"{name} must be a package-local symlink"
        target = os.readlink(link)
        assert target.startswith("../../installer/calamares/")
        resolved = link.resolve()
        assert resolved.is_file()
        assert resolved.is_relative_to(INSTALLER_DIR)
        actual_sum = hashlib.sha256(link.read_bytes()).hexdigest()
        assert actual_sum == expected_sum, f"checksum mismatch for {name}"

    unexpected = [
        path
        for path in CONFIG_PKG_DIR.iterdir()
        if path.is_symlink() and path.name not in sources
    ]
    assert unexpected == []


def test_config_pkgbuild_installs_canonical_layout_and_branding_links() -> None:
    pkgbuild = (CONFIG_PKG_DIR / "PKGBUILD").read_text(encoding="utf-8")

    expected_installs = (
        "$pkgdir/usr/share/calamares/settings.conf",
        "$pkgdir/usr/share/calamares/modules/users.conf",
        "$pkgdir/usr/share/calamares/modules/removeuser.conf",
        "$pkgdir/usr/share/calamares/branding/lithos/branding.desc",
        "$pkgdir/usr/lib/lithos-calamares/lithos_installer",
        "$pkgdir/usr/lib/lithos-calamares/lithos_postinstall.py",
        "$pkgdir/usr/lib/lithos-calamares/lithos_verify.py",
        "$pkgdir/usr/lib/calamares/modules/lithos_postinstall/main.py",
        "$pkgdir/usr/lib/calamares/modules/lithos_postinstall/module.desc",
        "$pkgdir/usr/lib/calamares/modules/lithos_verify/main.py",
        "$pkgdir/usr/lib/calamares/modules/lithos_verify/module.desc",
    )
    for destination in expected_installs:
        assert destination in pkgbuild

    # Artwork symlinks are owned by lithos-branding so archive-level namcap
    # can resolve targets within that same package.
    expected_branding_links = (
        "/usr/share/icons/hicolor/32x32/apps/lithos.png",
        "/usr/share/icons/hicolor/256x256/apps/lithos.png",
        "/usr/share/wallpapers/lithos/contents/images/1920x1080.png",
    )
    for target in expected_branding_links:
        assert f"ln -s {target}" not in pkgbuild

    branding_pkgbuild = (REPO_ROOT / "packages/lithos-branding/PKGBUILD").read_text(
        encoding="utf-8"
    )
    assert (
        'install -d -m0755 "$pkgdir/usr/share/calamares/branding/lithos"'
        in branding_pkgbuild
    )
    for target in expected_branding_links:
        assert f"ln -s {target}" in branding_pkgbuild

    for dependency in (
        "lithos-calamares",
        "lithos-branding",
        "firewalld",
        "rsync",
        "squashfs-tools",
    ):
        assert dependency in pkgbuild

    # The config package must not contain or stage live-only artifacts.
    for forbidden in ("airootfs", "pacman-init", "sudoers.d/lithos", "NOPASSWD"):
        assert forbidden not in pkgbuild


def test_source_branding_symlinks_still_point_to_lithos_branding() -> None:
    branding_dir = INSTALLER_DIR / "branding" / "lithos"
    for asset in (
        "lithos-icon-32.png",
        "lithos-icon-256.png",
        "lithos-wallpaper-1920x1080.png",
    ):
        link = branding_dir / asset
        assert link.is_symlink()
        assert link.resolve().is_relative_to(REPO_ROOT / "packages" / "lithos-branding")


@pytest.mark.parametrize(
    ("cli_name", "source_name"),
    [
        ("lithos-postinstall", "lithos_postinstall.py"),
        ("lithos-verify", "lithos_verify.py"),
    ],
)
def test_installed_cli_symlink_imports_core_from_lib_layout(
    tmp_path: Path, cli_name: str, source_name: str
) -> None:
    root = tmp_path / "root"
    lib_dir = root / "usr" / "lib" / "lithos-calamares"
    core_dest = lib_dir / "lithos_installer"
    shutil.copytree(
        INSTALLER_DIR / "modules" / "lithos_installer",
        core_dest,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    shutil.copy2(INSTALLER_DIR / source_name, lib_dir / source_name)

    bin_dir = root / "usr" / "bin"
    bin_dir.mkdir(parents=True)
    cli_link = bin_dir / cli_name
    cli_link.symlink_to(f"../lib/lithos-calamares/{source_name}")

    result = subprocess.run(
        [str(cli_link), "--help"],
        check=False,
        capture_output=True,
        text=True,
        env=_clean_python_env(),
        cwd=root,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert "usage:" in result.stdout


@pytest.mark.parametrize(
    "module_name",
    ["lithos_postinstall", "lithos_verify"],
)
def test_installed_calamares_wrapper_imports_installed_core(
    tmp_path: Path, module_name: str
) -> None:
    root = tmp_path / "root"
    lib_dir = root / "usr" / "lib" / "lithos-calamares"
    module_dir = root / "usr" / "lib" / "calamares" / "modules" / module_name
    shutil.copytree(
        INSTALLER_DIR / "modules" / "lithos_installer",
        lib_dir / "lithos_installer",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    module_dir.mkdir(parents=True)
    shutil.copy2(
        INSTALLER_DIR / "modules" / module_name / "main.py",
        module_dir / "main.py",
    )

    loader = tmp_path / "load_wrapper.py"
    loader.write_text(
        """
import importlib.util
import sys

path = sys.argv[1]
spec = importlib.util.spec_from_file_location("wrapper_under_test", path)
assert spec is not None and spec.loader is not None
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
import lithos_installer
print(lithos_installer.__file__)
""",
        encoding="utf-8",
    )

    result = subprocess.run(
        [sys.executable, str(loader), str(module_dir / "main.py")],
        check=False,
        capture_output=True,
        text=True,
        env=_clean_python_env(),
        cwd=tmp_path,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert str(lib_dir / "lithos_installer") in result.stdout


def test_prepublication_packages_are_not_wired_into_iso_lists() -> None:
    for list_name in ("packages.x86_64.minimal", "packages.x86_64"):
        lines = (REPO_ROOT / "iso" / list_name).read_text(encoding="utf-8").splitlines()
        packages = {
            line.split("#", 1)[0].strip()
            for line in lines
            if line.split("#", 1)[0].strip()
        }
        assert "lithos-calamares" not in packages
        assert "lithos-calamares-config" not in packages

    makefile = MAKEFILE.read_text(encoding="utf-8")
    assert "prepublication_pkgs=" in makefile
    assert "lithos-calamares lithos-calamares-config" in makefile
    assert "packages/lithos-calamares-config/" in makefile


def test_package_smoke_has_explicit_heavy_package_skip_policy() -> None:
    script = PACKAGE_SMOKE.read_text(encoding="utf-8")
    assert "--skip PACKAGE" in script
    assert "selected_packages" in script
    assert '"${selected_packages[@]}"' in script

    help_result = subprocess.run(
        ["bash", str(PACKAGE_SMOKE), "--help"],
        check=False,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert help_result.returncode == 0, help_result.stderr
    assert "--skip" in help_result.stdout

    bad_result = subprocess.run(
        ["bash", str(PACKAGE_SMOKE), "--not-a-real-option"],
        check=False,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert bad_result.returncode != 0
    assert "Unknown argument" in bad_result.stderr

    ci = CI_WORKFLOW.read_text(encoding="utf-8")
    assert "scripts/package-smoke.sh --skip lithos-calamares" in ci
