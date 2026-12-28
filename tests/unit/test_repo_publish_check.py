# SPDX-License-Identifier: GPL-3.0-only
"""Tests for scripts/repo-publish-check.sh (ADR-0013 publication gate)."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "repo-publish-check.sh"
GITHUB_ASSET_LIMIT = 2 * 1024 * 1024 * 1024


def _run_script(repo_dir: Path, gnupg_home: Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["GNUPGHOME"] = str(gnupg_home)
    return subprocess.run(
        [str(SCRIPT), "--repo-dir", str(repo_dir)],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


@pytest.fixture(scope="module")
def gnupg_home(tmp_path_factory: pytest.TempPathFactory) -> Path:
    if shutil.which("gpg") is None:
        pytest.skip("gpg is not installed")

    home = tmp_path_factory.mktemp("gnupg")
    home.chmod(0o700)
    env = os.environ.copy()
    env["GNUPGHOME"] = str(home)
    result = subprocess.run(
        [
            "gpg",
            "--batch",
            "--pinentry-mode",
            "loopback",
            "--passphrase",
            "",
            "--quick-generate-key",
            "Lithos Test Signing <test@lithos.invalid>",
            "ed25519",
            "sign",
            "0",
        ],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    if result.returncode != 0:
        pytest.skip(f"cannot generate test GPG key: {result.stderr.strip()}")
    return home


def _sign(path: Path, gnupg_home: Path) -> None:
    env = os.environ.copy()
    env["GNUPGHOME"] = str(gnupg_home)
    subprocess.run(
        ["gpg", "--batch", "--yes", "--detach-sign", "--output", f"{path}.sig", str(path)],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )


@pytest.fixture()
def publish_dir(tmp_path: Path, gnupg_home: Path) -> Path:
    repo_dir = tmp_path / "publish"
    repo_dir.mkdir()
    for name in (
        "lithos.db",
        "lithos.files",
        "lithos-test-1.0.0-1-any.pkg.tar.zst",
    ):
        path = repo_dir / name
        path.write_bytes(b"test artifact for " + name.encode())
        _sign(path, gnupg_home)
    return repo_dir


def test_valid_publish_directory_passes(publish_dir: Path, gnupg_home: Path) -> None:
    result = _run_script(publish_dir, gnupg_home)
    assert result.returncode == 0, result.stderr
    assert "Repository publish check passed" in result.stdout


def test_symlink_asset_is_rejected(publish_dir: Path, gnupg_home: Path) -> None:
    real = publish_dir / "lithos.db.real"
    db = publish_dir / "lithos.db"
    db.rename(real)
    db.symlink_to(real.name)
    result = _run_script(publish_dir, gnupg_home)
    assert result.returncode != 0
    assert "symlink" in result.stderr
    assert "lithos.db" in result.stderr


def test_invalid_signature_is_rejected(publish_dir: Path, gnupg_home: Path) -> None:
    with (publish_dir / "lithos.db").open("ab") as handle:
        handle.write(b"tampered")
    result = _run_script(publish_dir, gnupg_home)
    assert result.returncode != 0
    assert "invalid GPG signature" in result.stderr


def test_missing_signature_is_rejected(publish_dir: Path, gnupg_home: Path) -> None:
    (publish_dir / "lithos.db.sig").unlink()
    result = _run_script(publish_dir, gnupg_home)
    assert result.returncode != 0
    assert "lithos.db.sig is missing" in result.stderr


def test_oversized_asset_is_rejected(publish_dir: Path, gnupg_home: Path) -> None:
    oversized = publish_dir / "lithos-oversized-0.1.0-1-any.pkg.tar.zst"
    oversized.touch()
    os.truncate(oversized, GITHUB_ASSET_LIMIT)
    result = _run_script(publish_dir, gnupg_home)
    assert result.returncode != 0
    assert "GitHub Releases assets must be smaller than 2 GiB" in result.stderr
    assert oversized.name in result.stderr
