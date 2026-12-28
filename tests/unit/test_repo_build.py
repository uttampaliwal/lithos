# SPDX-License-Identifier: GPL-3.0-only
"""Offline tests for scripts/repo-build.sh dependency planning."""

from __future__ import annotations

import io
import json
import os
import re
import shutil
import stat
import subprocess
import tarfile
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "repo-build.sh"
PLAN_LINE = re.compile(r"^\s+\d+\. (\S+) \(")

pytestmark = pytest.mark.skipif(
    shutil.which("makepkg") is None or shutil.which("pacman") is None,
    reason="repo-build.sh metadata planning requires makepkg and pacman",
)


def _write_package(
    packages_dir: Path,
    pkgname: str,
    *,
    depends: list[str] | None = None,
    makedepends: list[str] | None = None,
    provides: list[str] | None = None,
) -> None:
    directory = packages_dir / pkgname
    directory.mkdir(parents=True)
    lines = [
        f"pkgname={pkgname}",
        "pkgver=1.0",
        "pkgrel=1",
        "arch=('any')",
    ]
    for key, values in (
        ("depends", depends),
        ("makedepends", makedepends),
        ("provides", provides),
    ):
        if values:
            rendered = " ".join(f"'{value}'" for value in values)
            lines.append(f"{key}=({rendered})")
    lines.append("package() { :; }")
    (directory / "PKGBUILD").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_archive(
    repo_dir: Path,
    pkgname: str,
    *,
    version: str = "1.0-1",
) -> Path:
    repo_dir.mkdir(parents=True, exist_ok=True)
    archive = repo_dir / f"{pkgname}-{version}-any.pkg.tar.gz"
    pkginfo = (
        f"pkgname = {pkgname}\npkgver = {version}\narch = any\nsize = 1\n"
    ).encode()
    with tarfile.open(archive, "w:gz") as tar:
        info = tarfile.TarInfo(".PKGINFO")
        info.size = len(pkginfo)
        info.mtime = 0
        info.mode = 0o644
        tar.addfile(info, io.BytesIO(pkginfo))
    return archive


def _write_executable(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


@pytest.fixture()
def repo_tree(tmp_path: Path) -> Path:
    tree = tmp_path / "repo"
    (tree / "scripts").mkdir(parents=True)
    shutil.copy2(SCRIPT, tree / "scripts" / "repo-build.sh")
    (tree / "packages").mkdir()
    (tmp_path / "tmp").mkdir()
    return tree


def _run(
    tree: Path,
    *args: str,
    path_prefix: Path | None = None,
    env_extra: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    for key in ("LITHOS_GPG_KEY", "LITHOS_REPO_DIR", "REPO_DIR"):
        env.pop(key, None)
    env["LITHOS_REPO_WORK_DIR"] = str(tree.parent / "work")
    env["TMPDIR"] = str(tree.parent / "tmp")
    if path_prefix is not None:
        env["PATH"] = f"{path_prefix}:{env.get('PATH', '/usr/bin:/bin')}"
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [str(tree / "scripts" / "repo-build.sh"), *args],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


def _planned_names(stdout: str) -> list[str]:
    names = []
    for line in stdout.splitlines():
        match = PLAN_LINE.match(line)
        if match:
            names.append(match.group(1))
    return names


def test_dry_run_orders_local_dependencies_topologically(
    repo_tree: Path, tmp_path: Path
) -> None:
    packages = repo_tree / "packages"
    _write_package(packages, "lithos-app", depends=["lithos-base", "lithos-mid"])
    _write_package(packages, "lithos-base")
    _write_package(packages, "lithos-mid", depends=["lithos-base"])
    repo_dir = tmp_path / "repo-output"

    result = _run(
        repo_tree,
        "--dry-run",
        "--clean-chroot",
        "--repo-dir",
        str(repo_dir),
    )
    assert result.returncode == 0, result.stderr
    assert _planned_names(result.stdout) == [
        "lithos-base",
        "lithos-mid",
        "lithos-app",
    ]
    extra_lines = [
        line for line in result.stdout.splitlines() if "extra-x86_64-build --" in line
    ]
    assert len(extra_lines) == 2
    assert "-I planned-archive:lithos-base" in extra_lines[0]
    assert "-I planned-archive:lithos-mid" not in extra_lines[0]
    assert "-I planned-archive:lithos-base" in extra_lines[1]
    assert "-I planned-archive:lithos-mid" in extra_lines[1]
    assert not repo_dir.exists()
    assert not (repo_tree / "build").exists()


def test_dry_run_detects_dependency_cycle(repo_tree: Path) -> None:
    packages = repo_tree / "packages"
    _write_package(packages, "lithos-alpha", depends=["lithos-beta"])
    _write_package(packages, "lithos-beta", depends=["lithos-alpha"])

    result = _run(repo_tree, "--dry-run", "--local")
    assert result.returncode != 0
    assert "Dependency cycle detected" in result.stderr
    assert "lithos-alpha" in result.stderr
    assert "lithos-beta" in result.stderr


def test_dry_run_reports_missing_reserved_local_dependency(repo_tree: Path) -> None:
    _write_package(
        repo_tree / "packages",
        "lithos-app",
        depends=["lithos-missing>=2.0"],
    )

    result = _run(repo_tree, "--dry-run", "--local")
    assert result.returncode != 0
    assert "Missing local package" in result.stderr
    assert "lithos-app" in result.stderr
    assert "lithos-missing" in result.stderr


def test_dry_run_clean_chroot_plan_uses_verified_dependency_archives(
    repo_tree: Path, tmp_path: Path
) -> None:
    packages = repo_tree / "packages"
    _write_package(packages, "lithos-base")
    _write_package(packages, "lithos-mid", depends=["lithos-base"])
    _write_package(packages, "lithos-app", depends=["lithos-mid"])

    repo_dir = tmp_path / "repo-output"
    base_archive = _write_archive(repo_dir, "lithos-base")
    mid_archive = _write_archive(repo_dir, "lithos-mid")

    result = _run(
        repo_tree,
        "--dry-run",
        "--clean-chroot",
        "--repo-dir",
        str(repo_dir),
        "lithos-app",
    )
    assert result.returncode == 0, result.stderr
    assert _planned_names(result.stdout) == ["lithos-app"]
    assert (
        f"extra-x86_64-build -- -I {base_archive} -I {mid_archive}"
    ) in result.stdout


def test_clean_chroot_plan_fails_without_dependency_archive(
    repo_tree: Path, tmp_path: Path
) -> None:
    packages = repo_tree / "packages"
    _write_package(packages, "lithos-base")
    _write_package(packages, "lithos-app", depends=["lithos-base"])
    repo_dir = tmp_path / "empty-repo"
    repo_dir.mkdir()

    result = _run(
        repo_tree,
        "--dry-run",
        "--clean-chroot",
        "--repo-dir",
        str(repo_dir),
        "lithos-app",
    )
    assert result.returncode != 0
    assert "requires local dependency 'lithos-base'" in result.stderr
    assert "Build 'lithos-base' first" in result.stderr


def test_clean_chroot_build_invokes_extra_with_dash_i_arguments(
    repo_tree: Path, tmp_path: Path
) -> None:
    packages = repo_tree / "packages"
    _write_package(packages, "lithos-base")
    _write_package(packages, "lithos-app", depends=["lithos-base"])

    tool_bin = tmp_path / "tools"
    tool_bin.mkdir()
    extra_log = tmp_path / "extra.log"
    repo_add_log = tmp_path / "repo-add.log"

    _write_executable(
        tool_bin / "extra-x86_64-build",
        """#!/usr/bin/env python3
import io
import json
import os
import re
import sys
import tarfile
from pathlib import Path

log = Path(os.environ["FAKE_EXTRA_LOG"])
with log.open("a", encoding="utf-8") as handle:
    handle.write(json.dumps(sys.argv[1:]) + "\\n")

text = Path("PKGBUILD").read_text(encoding="utf-8")

def field(name: str) -> str:
    match = re.search(rf"^{name}=(.+)$", text, re.MULTILINE)
    assert match, f"missing {name}"
    return match.group(1).strip().strip("'\\"")

pkgname = field("pkgname")
pkgver = field("pkgver")
pkgrel = field("pkgrel")
arch = field("arch").strip("()").strip("'")
pkgdest = Path(os.environ.get("PKGDEST", "."))
archive = pkgdest / f"{pkgname}-{pkgver}-{pkgrel}-{arch}.pkg.tar.gz"
pkginfo = (
    f"pkgname = {pkgname}\\n"
    f"pkgver = {pkgver}-{pkgrel}\\n"
    f"arch = {arch}\\n"
    "size = 1\\n"
).encode()
with tarfile.open(archive, "w:gz") as tar:
    info = tarfile.TarInfo(".PKGINFO")
    info.size = len(pkginfo)
    info.mtime = 0
    info.mode = 0o644
    tar.addfile(info, io.BytesIO(pkginfo))
""",
    )
    _write_executable(
        tool_bin / "repo-add",
        """#!/bin/sh
printf '%s\\n' "$*" >> "$FAKE_REPO_ADD_LOG"
exit 0
""",
    )
    _write_executable(tool_bin / "namcap", "#!/bin/sh\nexit 0\n")

    repo_dir = tmp_path / "repo-output"
    result = _run(
        repo_tree,
        "--clean-chroot",
        "--repo-dir",
        str(repo_dir),
        path_prefix=tool_bin,
        env_extra={
            "FAKE_EXTRA_LOG": str(extra_log),
            "FAKE_REPO_ADD_LOG": str(repo_add_log),
        },
    )
    assert result.returncode == 0, result.stderr
    assert result.stderr.count("UNSIGNED") >= 1

    calls = [
        json.loads(line) for line in extra_log.read_text(encoding="utf-8").splitlines()
    ]
    base_archive = repo_dir / "lithos-base-1.0-1-any.pkg.tar.gz"
    app_archive = repo_dir / "lithos-app-1.0-1-any.pkg.tar.gz"
    assert base_archive.is_file()
    assert app_archive.is_file()
    assert calls == [
        [],
        ["--", "-I", str(base_archive)],
    ]
    repo_add_args = repo_add_log.read_text(encoding="utf-8").split()
    assert str(base_archive) in repo_add_args
    assert str(app_archive) in repo_add_args


def test_dry_run_local_plan_uses_makepkg_without_dependency_injection(
    repo_tree: Path, tmp_path: Path
) -> None:
    packages = repo_tree / "packages"
    _write_package(packages, "lithos-base")
    _write_package(packages, "lithos-app", depends=["lithos-base"])
    repo_dir = tmp_path / "repo-output"

    result = _run(
        repo_tree,
        "--dry-run",
        "--local",
        "--repo-dir",
        str(repo_dir),
    )
    assert result.returncode == 0, result.stderr
    assert _planned_names(result.stdout) == ["lithos-base", "lithos-app"]
    assert result.stdout.count("makepkg --nodeps --noconfirm") == 2
    assert "extra-x86_64-build" not in result.stdout
    assert " -I " not in result.stdout


def test_clean_chroot_requires_extra_x86_64_build(
    repo_tree: Path, tmp_path: Path
) -> None:
    _write_package(repo_tree / "packages", "lithos-base")
    restricted_bin = tmp_path / "restricted-bin"
    restricted_bin.mkdir()
    for tool in ("bash", "dirname", "awk", "makepkg", "repo-add"):
        resolved = shutil.which(tool)
        assert resolved is not None
        (restricted_bin / tool).symlink_to(resolved)

    repo_dir = tmp_path / "repo-output"
    result = _run(
        repo_tree,
        "--clean-chroot",
        "--repo-dir",
        str(repo_dir),
        env_extra={"PATH": str(restricted_bin)},
    )
    assert result.returncode != 0
    assert "extra-x86_64-build (devtools) is not installed" in result.stderr
    assert not repo_dir.exists()
