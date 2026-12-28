# SPDX-License-Identifier: GPL-3.0-only
"""Offline tests for the lithos-keyring package files."""

from __future__ import annotations

import hashlib
import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
KEYRING_DIR = REPO_ROOT / "packages" / "lithos-keyring"
MASTER_FPR = "A47983A166F45DCE40B4F1023275A3B627D50F47"
SIGNING_FPR = "B844C3EE96D7A210443B48417F863EF91417BE21"


def _write_executable(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


def _run_install_function(
    tmp_path: Path,
    function: str,
    *,
    present: bool = True,
    list_rc: int = 0,
) -> tuple[subprocess.CompletedProcess[str], list[str]]:
    log = tmp_path / "pacman-key.log"
    script = KEYRING_DIR / "lithos-keyring.install"
    if present:
        binary = tmp_path / "usr" / "bin" / "pacman-key"
        binary.parent.mkdir(parents=True, exist_ok=True)
        _write_executable(
            binary,
            f"""#!/bin/sh
printf '%s\\n' "$*" >> "{log}"
if [ "$1" = "-l" ]; then
    exit {list_rc}
fi
exit 0
""",
        )
    env = os.environ.copy()
    result = subprocess.run(
        ["sh", "-c", '. "$1"; "$2"', "sh", str(script), function],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    calls = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    return result, calls


def test_install_scriptlet_has_valid_posix_syntax() -> None:
    script = KEYRING_DIR / "lithos-keyring.install"
    result = subprocess.run(
        ["sh", "-n", str(script)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("function", ["post_install", "post_upgrade"])
def test_install_scriptlet_populates_lithos_keyring(
    tmp_path: Path, function: str
) -> None:
    result, calls = _run_install_function(tmp_path, function)
    assert result.returncode == 0, result.stderr
    assert calls == ["-l", "--populate lithos"]


@pytest.mark.parametrize("function", ["post_install", "post_upgrade"])
def test_install_scriptlet_skips_when_keyring_is_not_initialized(
    tmp_path: Path, function: str
) -> None:
    result, calls = _run_install_function(tmp_path, function, list_rc=1)
    assert result.returncode == 0, result.stderr
    assert calls == ["-l"]


@pytest.mark.parametrize("function", ["post_install", "post_upgrade"])
def test_install_scriptlet_skips_when_pacman_key_is_absent(
    tmp_path: Path, function: str
) -> None:
    result, calls = _run_install_function(tmp_path, function, present=False)
    assert result.returncode == 0, result.stderr
    assert calls == []


def test_trusted_file_pins_only_the_certify_master_fingerprint() -> None:
    trusted = (KEYRING_DIR / "lithos-trusted").read_text(encoding="utf-8")
    assert trusted == f"{MASTER_FPR}:4:\n"


def test_revoked_file_starts_empty() -> None:
    revoked = (KEYRING_DIR / "lithos-revoked").read_text(encoding="utf-8")
    assert revoked == ""


def test_srcinfo_metadata_and_checksums_match_keyring_files() -> None:
    srcinfo = (KEYRING_DIR / ".SRCINFO").read_text(encoding="utf-8")
    sources = []
    sums = []
    for line in srcinfo.splitlines():
        fields = line.strip().split(" = ", 1)
        if len(fields) != 2:
            continue
        key, value = fields
        if key == "source":
            sources.append(value)
        elif key == "sha256sums":
            sums.append(value)

    assert sources == ["lithos.gpg", "lithos-trusted", "lithos-revoked"]
    assert len(sums) == len(sources)
    for name, expected in zip(sources, sums, strict=True):
        actual = hashlib.sha256((KEYRING_DIR / name).read_bytes()).hexdigest()
        assert actual == expected, f"sha256sums mismatch for {name}"
    assert "install = lithos-keyring.install" in srcinfo
    assert "depends = pacman" in srcinfo


def test_pkgbuild_installs_only_public_keyring_files() -> None:
    pkgbuild = (KEYRING_DIR / "PKGBUILD").read_text(encoding="utf-8")
    for name in ("lithos.gpg", "lithos-trusted", "lithos-revoked"):
        assert f'"$pkgdir/usr/share/pacman/keyrings/{name}"' in pkgbuild
    assert "lithos-master.asc" not in pkgbuild
    assert "lithos-revoke.asc" not in pkgbuild


@pytest.mark.skipif(shutil.which("gpg") is None, reason="gpg is not installed")
def test_public_key_has_expected_fingerprints_and_no_secret_material() -> None:
    public_key = KEYRING_DIR / "lithos.gpg"
    result = subprocess.run(
        [
            "gpg",
            "--batch",
            "--show-keys",
            "--with-colons",
            "--fingerprint",
            str(public_key),
        ],
        capture_output=True,
        text=True,
        check=True,
    )

    primary_fprs: list[str] = []
    subkey_fprs: list[str] = []
    current_record = ""
    for line in result.stdout.splitlines():
        fields = line.split(":")
        if fields[0] == "pub":
            current_record = "pub"
        elif fields[0] == "sub":
            current_record = "sub"
        elif fields[0] == "fpr":
            if current_record == "pub":
                primary_fprs.append(fields[9])
            elif current_record == "sub":
                subkey_fprs.append(fields[9])

    assert primary_fprs == [MASTER_FPR]
    assert subkey_fprs == [SIGNING_FPR]

    packets = subprocess.run(
        ["gpg", "--batch", "--list-packets", str(public_key)],
        capture_output=True,
        text=True,
        check=True,
    )
    assert ":secret key packet:" not in packets.stdout
    assert ":secret sub key packet:" not in packets.stdout
    assert ":public key packet:" in packets.stdout
