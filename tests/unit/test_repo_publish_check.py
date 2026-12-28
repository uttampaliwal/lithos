# SPDX-License-Identifier: GPL-3.0-only
"""Tests for scripts/repo-publish-check.sh (ADR-0013 publication gate)."""

from __future__ import annotations

import io
import os
import shutil
import subprocess
import tarfile
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "repo-publish-check.sh"
GITHUB_ASSET_LIMIT = 2 * 1024 * 1024 * 1024
BASE_PACKAGE = "lithos-test-1.0.0-1-any.pkg.tar.zst"


def _gpg_env(gnupg_home: Path) -> dict[str, str]:
    env = os.environ.copy()
    env["GNUPGHOME"] = str(gnupg_home)
    return env


def _generate_key(gnupg_home: Path, uid: str) -> str:
    result = subprocess.run(
        [
            "gpg",
            "--batch",
            "--pinentry-mode",
            "loopback",
            "--passphrase",
            "",
            "--quick-generate-key",
            uid,
            "ed25519",
            "sign",
            "0",
        ],
        capture_output=True,
        text=True,
        env=_gpg_env(gnupg_home),
        check=False,
    )
    if result.returncode != 0:
        pytest.skip(f"cannot generate test GPG key: {result.stderr.strip()}")

    listing = subprocess.run(
        ["gpg", "--batch", "--with-colons", "--list-keys", uid],
        capture_output=True,
        text=True,
        env=_gpg_env(gnupg_home),
        check=True,
    )
    for line in listing.stdout.splitlines():
        fields = line.split(":")
        if fields[0] == "fpr":
            return fields[9]
    raise AssertionError(f"no fingerprint found for test key {uid}")


@pytest.fixture(scope="module")
def gnupg_home(tmp_path_factory: pytest.TempPathFactory) -> Path:
    if shutil.which("gpg") is None:
        pytest.skip("gpg is not installed")

    home = tmp_path_factory.mktemp("gnupg")
    home.chmod(0o700)
    _generate_key(home, "Lithos Test Signing <test@lithos.invalid>")
    return home


@pytest.fixture(scope="module")
def gpg_fingerprint(gnupg_home: Path) -> str:
    listing = subprocess.run(
        ["gpg", "--batch", "--with-colons", "--list-keys", "test@lithos.invalid"],
        capture_output=True,
        text=True,
        env=_gpg_env(gnupg_home),
        check=True,
    )
    for line in listing.stdout.splitlines():
        fields = line.split(":")
        if fields[0] == "fpr":
            return fields[9]
    raise AssertionError("test GPG fingerprint not found")


@pytest.fixture(scope="module")
def other_gpg_fingerprint(gnupg_home: Path) -> str:
    return _generate_key(gnupg_home, "Other Test Signing <other@lithos.invalid>")


def _sign(path: Path, gnupg_home: Path, fingerprint: str | None = None) -> None:
    command = [
        "gpg",
        "--batch",
        "--yes",
        "--detach-sign",
        "--output",
        f"{path}.sig",
    ]
    if fingerprint is not None:
        command.extend(["--local-user", fingerprint])
    command.append(str(path))
    subprocess.run(
        command,
        check=True,
        capture_output=True,
        text=True,
        env=_gpg_env(gnupg_home),
    )


def _tar_gz_bytes(entries: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for name, data in entries.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mtime = 0
            info.mode = 0o644
            tar.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


def _write_repo_metadata(
    repo_dir: Path, package_filenames: list[str], gnupg_home: Path
) -> None:
    desc_entries: dict[str, bytes] = {}
    files_entries: dict[str, bytes] = {}
    for filename in package_filenames:
        pkgdir = filename.split(".pkg.tar.", 1)[0]
        desc_entries[f"{pkgdir}/desc"] = (
            f"%FILENAME%\n{filename}\n\n%NAME%\n{pkgdir}\n"
        ).encode()
        files_entries[f"{pkgdir}/files"] = b"%FILES%\nusr/\n"

    db = repo_dir / "lithos.db"
    files = repo_dir / "lithos.files"
    db.write_bytes(_tar_gz_bytes(desc_entries))
    files.write_bytes(_tar_gz_bytes(files_entries))
    _sign(db, gnupg_home)
    _sign(files, gnupg_home)


def _run_script(
    repo_dir: Path,
    gnupg_home: Path,
    gpg_key: str | None = None,
    *,
    use_env: bool = False,
) -> subprocess.CompletedProcess[str]:
    env = _gpg_env(gnupg_home)
    env.pop("LITHOS_GPG_KEY", None)
    command = [str(SCRIPT), "--repo-dir", str(repo_dir)]
    if gpg_key is not None:
        if use_env:
            env["LITHOS_GPG_KEY"] = gpg_key
        else:
            command.extend(["--gpg-key", gpg_key])
    return subprocess.run(
        command,
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


@pytest.fixture()
def publish_dir(tmp_path: Path, gnupg_home: Path) -> Path:
    repo_dir = tmp_path / "publish"
    repo_dir.mkdir()
    package = repo_dir / BASE_PACKAGE
    package.write_bytes(b"test package archive")
    _write_repo_metadata(repo_dir, [BASE_PACKAGE], gnupg_home)
    _sign(package, gnupg_home)
    return repo_dir


def test_valid_publish_directory_passes(
    publish_dir: Path, gnupg_home: Path, gpg_fingerprint: str
) -> None:
    result = _run_script(publish_dir, gnupg_home, gpg_fingerprint)
    assert result.returncode == 0, result.stderr
    assert "Repository publish check passed" in result.stdout
    assert gpg_fingerprint in result.stdout


def test_valid_publish_directory_accepts_env_pin(
    publish_dir: Path, gnupg_home: Path, gpg_fingerprint: str
) -> None:
    result = _run_script(publish_dir, gnupg_home, gpg_fingerprint, use_env=True)
    assert result.returncode == 0, result.stderr
    assert "Repository publish check passed" in result.stdout


def test_missing_gpg_key_pin_is_rejected(publish_dir: Path, gnupg_home: Path) -> None:
    result = _run_script(publish_dir, gnupg_home)
    assert result.returncode != 0
    assert "expected GPG fingerprint is required" in result.stderr


def test_wrong_pinned_fingerprint_is_rejected(
    publish_dir: Path,
    gnupg_home: Path,
    other_gpg_fingerprint: str,
) -> None:
    result = _run_script(publish_dir, gnupg_home, other_gpg_fingerprint)
    assert result.returncode != 0
    assert "does not match pinned fingerprint" in result.stderr
    assert other_gpg_fingerprint in result.stderr


def test_asset_signed_by_unpinned_key_in_same_keyring_is_rejected(
    publish_dir: Path,
    gnupg_home: Path,
    gpg_fingerprint: str,
    other_gpg_fingerprint: str,
) -> None:
    package = publish_dir / BASE_PACKAGE
    _sign(package, gnupg_home, other_gpg_fingerprint)
    result = _run_script(publish_dir, gnupg_home, gpg_fingerprint)
    assert result.returncode != 0
    assert "does not match pinned fingerprint" in result.stderr
    assert other_gpg_fingerprint in result.stderr
    assert BASE_PACKAGE in result.stderr


def test_archive_not_listed_in_db_is_rejected(
    publish_dir: Path, gnupg_home: Path, gpg_fingerprint: str
) -> None:
    orphan = publish_dir / "lithos-orphan-0.1.0-1-any.pkg.tar.zst"
    orphan.write_bytes(b"unlisted package")
    _sign(orphan, gnupg_home)
    result = _run_script(publish_dir, gnupg_home, gpg_fingerprint)
    assert result.returncode != 0
    assert "not listed in lithos.db" in result.stderr
    assert orphan.name in result.stderr


def test_db_entry_missing_archive_is_rejected(
    publish_dir: Path, gnupg_home: Path, gpg_fingerprint: str
) -> None:
    missing = "lithos-missing-0.1.0-1-any.pkg.tar.zst"
    _write_repo_metadata(publish_dir, [BASE_PACKAGE, missing], gnupg_home)
    result = _run_script(publish_dir, gnupg_home, gpg_fingerprint)
    assert result.returncode != 0
    assert "missing from the staging directory" in result.stderr
    assert missing in result.stderr


def test_db_listed_symlink_archive_is_rejected(
    publish_dir: Path, gnupg_home: Path, gpg_fingerprint: str
) -> None:
    package = publish_dir / BASE_PACKAGE
    real = publish_dir / "real-package.pkg.tar.zst"
    package.rename(real)
    package.symlink_to(real.name)
    result = _run_script(publish_dir, gnupg_home, gpg_fingerprint)
    assert result.returncode != 0
    assert "symlink" in result.stderr
    assert "staging path is a symlink" in result.stderr


def test_duplicate_raw_db_archive_is_rejected(
    publish_dir: Path, gnupg_home: Path, gpg_fingerprint: str
) -> None:
    shutil.copy2(publish_dir / "lithos.db", publish_dir / "lithos.db.tar.gz")
    shutil.copy2(publish_dir / "lithos.db.sig", publish_dir / "lithos.db.tar.gz.sig")
    result = _run_script(publish_dir, gnupg_home, gpg_fingerprint)
    assert result.returncode != 0
    assert "raw repo-add metadata lithos.db.tar.gz" in result.stderr


def test_symlink_asset_is_rejected(
    publish_dir: Path, gnupg_home: Path, gpg_fingerprint: str
) -> None:
    real = publish_dir / "lithos.db.real"
    db = publish_dir / "lithos.db"
    db.rename(real)
    db.symlink_to(real.name)
    result = _run_script(publish_dir, gnupg_home, gpg_fingerprint)
    assert result.returncode != 0
    assert "symlink" in result.stderr
    assert "lithos.db" in result.stderr


def test_invalid_signature_is_rejected(
    publish_dir: Path, gnupg_home: Path, gpg_fingerprint: str
) -> None:
    with (publish_dir / "lithos.db").open("ab") as handle:
        handle.write(b"tampered")
    result = _run_script(publish_dir, gnupg_home, gpg_fingerprint)
    assert result.returncode != 0
    assert "invalid GPG signature" in result.stderr


def test_missing_signature_is_rejected(
    publish_dir: Path, gnupg_home: Path, gpg_fingerprint: str
) -> None:
    (publish_dir / "lithos.db.sig").unlink()
    result = _run_script(publish_dir, gnupg_home, gpg_fingerprint)
    assert result.returncode != 0
    assert "lithos.db.sig is missing" in result.stderr


def test_oversized_asset_is_rejected(
    publish_dir: Path, gnupg_home: Path, gpg_fingerprint: str
) -> None:
    oversized = publish_dir / "lithos-oversized-0.1.0-1-any.pkg.tar.zst"
    oversized.touch()
    os.truncate(oversized, GITHUB_ASSET_LIMIT)
    result = _run_script(publish_dir, gnupg_home, gpg_fingerprint)
    assert result.returncode != 0
    assert "GitHub Releases assets must be smaller than 2 GiB" in result.stderr
    assert str(GITHUB_ASSET_LIMIT) in result.stderr
    assert oversized.name in result.stderr
