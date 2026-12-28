# SPDX-License-Identifier: GPL-3.0-only
"""Tests for packages/lithos-hooks scripts and hook definitions."""

from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
HOOKS_DIR = REPO_ROOT / "packages" / "lithos-hooks"
PLYMOUTH_PACKAGE_DIR = REPO_ROOT / "packages" / "lithos-plymouth-theme"
PLYMOUTH_SCRIPT = HOOKS_DIR / "lithos-plymouth-theme"
BOOT_SCRIPT = HOOKS_DIR / "lithos-systemd-boot"


def _write_executable(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


def _fake_tool(directory: Path, name: str, log: Path) -> None:
    _write_executable(
        directory / name,
        f"""#!/bin/sh
printf '%s\\n' "$*" >> {log}
""",
    )


def _run_script(
    script: Path,
    args: list[str],
    *,
    env: dict[str, str],
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(script), *args],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


@pytest.fixture()
def tool_bin(tmp_path: Path) -> Path:
    directory = tmp_path / "bin"
    directory.mkdir()
    return directory


def _hook_env(tmp_path: Path, tool_bin: Path) -> dict[str, str]:
    env = os.environ.copy()
    env["PATH"] = f"{tool_bin}:{env.get('PATH', '/usr/bin:/bin')}"
    env["LITHOS_PLYMOUTH_CONF"] = str(tmp_path / "plymouthd.conf")
    env["LITHOS_PLYMOUTH_THEME_DIR"] = str(tmp_path / "themes" / "lithos")
    (tmp_path / "themes" / "lithos").mkdir(parents=True)
    (tmp_path / "themes" / "lithos" / "lithos.plymouth").write_text(
        "[Plymouth Theme]\nName=Lithos\n", encoding="utf-8"
    )
    return env


def _write_bootctl(
    tool_bin: Path,
    log: Path,
    *,
    esp_path: str | None,
    print_exit: int = 0,
    update_exit: int = 0,
) -> None:
    print_block = (
        f"""    printf '%s\\n' "{esp_path}"
"""
        if esp_path is not None
        else ""
    )
    _write_executable(
        tool_bin / "bootctl",
        f"""#!/bin/sh
printf '%s\\n' "$*" >> {log}
if [ "$1" = "--print-esp-path" ]; then
{print_block}    exit {print_exit}
fi
if [ "$1" = "--variables=no" ]; then
    exit {update_exit}
fi
exit 0
""",
    )


def _write_mountpoint(tool_bin: Path, *, exit_code: int) -> None:
    _write_executable(
        tool_bin / "mountpoint",
        f"""#!/bin/sh
exit {exit_code}
""",
    )


def test_hook_definition_files_reference_existing_scripts() -> None:
    hooks = sorted(HOOKS_DIR.glob("*.hook"))
    assert hooks
    for hook in hooks:
        text = hook.read_text(encoding="utf-8")
        assert "[Trigger]" in text
        assert "[Action]" in text
        assert "When = PostTransaction" in text
        assert "Type = Package" in text
        exec_lines = [line for line in text.splitlines() if line.startswith("Exec = ")]
        assert len(exec_lines) == 1
        exec_path = Path(exec_lines[0].split("=", 1)[1].strip().split()[0])
        source_name = exec_path.name
        assert (HOOKS_DIR / source_name).is_file()
        assert os.access(HOOKS_DIR / source_name, os.X_OK)


def test_plymouth_hook_runs_before_mkinitcpio_install_hook() -> None:
    hook = HOOKS_DIR / "80-lithos-plymouth-theme.hook"
    assert hook.is_file()
    assert hook.name < "90-mkinitcpio-install.hook"
    text = hook.read_text(encoding="utf-8")
    assert "Target = lithos-plymouth-theme" in text
    assert "Depends = plymouth" in text

    pkgbuild = (HOOKS_DIR / "PKGBUILD").read_text(encoding="utf-8")
    assert "$pkgdir/usr/share/libalpm/hooks/80-lithos-plymouth-theme.hook" in pkgbuild
    assert "95-lithos-plymouth-theme.hook" not in pkgbuild


def test_plymouth_theme_package_ships_initcpio_trigger_hook() -> None:
    trigger_hook = PLYMOUTH_PACKAGE_DIR / "lithos-plymouth-theme.mkinitcpio"
    assert trigger_hook.is_file()
    text = trigger_hook.read_text(encoding="utf-8")
    assert "build()" in text
    assert "help()" in text
    assert "Do not add lithos-plymouth-theme to HOOKS=" in text

    build_result = subprocess.run(
        ["bash", "-c", 'source "$1"; build', "bash", str(trigger_hook)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert build_result.returncode == 0, build_result.stderr
    assert build_result.stdout == ""
    assert build_result.stderr == ""

    help_result = subprocess.run(
        ["bash", "-c", 'source "$1"; help', "bash", str(trigger_hook)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert help_result.returncode == 0, help_result.stderr
    assert "Trigger-only hook" in help_result.stdout
    assert help_result.stderr == ""

    pkgbuild = (PLYMOUTH_PACKAGE_DIR / "PKGBUILD").read_text(encoding="utf-8")
    assert "'lithos-plymouth-theme.mkinitcpio'" in pkgbuild
    assert "$pkgdir/usr/lib/initcpio/install/lithos-plymouth-theme" in pkgbuild


def test_plymouth_hook_selects_theme_without_rebuilding_initramfs(
    tmp_path: Path, tool_bin: Path
) -> None:
    log = tmp_path / "calls.log"
    _fake_tool(tool_bin, "plymouth-set-default-theme", log)
    _fake_tool(tool_bin, "mkinitcpio", log)
    env = _hook_env(tmp_path, tool_bin)

    result = _run_script(PLYMOUTH_SCRIPT, [], env=env)
    assert result.returncode == 0, result.stderr
    assert log.read_text(encoding="utf-8").splitlines() == ["lithos"]


def test_plymouth_preserves_explicit_other_theme(
    tmp_path: Path, tool_bin: Path
) -> None:
    log = tmp_path / "calls.log"
    _fake_tool(tool_bin, "plymouth-set-default-theme", log)
    env = _hook_env(tmp_path, tool_bin)
    (tmp_path / "plymouthd.conf").write_text("[Daemon]\nTheme=bgrt\n", encoding="utf-8")

    result = _run_script(PLYMOUTH_SCRIPT, [], env=env)
    assert result.returncode == 0, result.stderr
    assert not log.exists()


def test_plymouth_ignores_commented_theme_and_selects_lithos(
    tmp_path: Path, tool_bin: Path
) -> None:
    log = tmp_path / "calls.log"
    _fake_tool(tool_bin, "plymouth-set-default-theme", log)
    env = _hook_env(tmp_path, tool_bin)
    (tmp_path / "plymouthd.conf").write_text(
        "[Daemon]\n#Theme=bgrt\nShowDelay=0\n", encoding="utf-8"
    )

    result = _run_script(PLYMOUTH_SCRIPT, [], env=env)
    assert result.returncode == 0, result.stderr
    assert log.read_text(encoding="utf-8").splitlines() == ["lithos"]


def test_plymouth_refreshes_selected_lithos_theme_without_duplicate_rebuild(
    tmp_path: Path, tool_bin: Path
) -> None:
    log = tmp_path / "calls.log"
    _fake_tool(tool_bin, "plymouth-set-default-theme", log)
    _fake_tool(tool_bin, "mkinitcpio", log)
    env = _hook_env(tmp_path, tool_bin)
    (tmp_path / "plymouthd.conf").write_text(
        "[Daemon]\nTheme=lithos # custom comment\nShowDelay=0\n", encoding="utf-8"
    )

    result = _run_script(PLYMOUTH_SCRIPT, [], env=env)
    assert result.returncode == 0, result.stderr
    assert log.read_text(encoding="utf-8").splitlines() == ["lithos"]


def test_plymouth_script_skips_when_tool_is_absent(tmp_path: Path) -> None:
    env = _hook_env(tmp_path, tmp_path / "no-bin")
    empty_bin = tmp_path / "empty-bin"
    empty_bin.mkdir()
    env["PATH"] = str(empty_bin)
    result = _run_script(PLYMOUTH_SCRIPT, [], env=env)
    assert result.returncode == 0, result.stderr


def test_plymouth_script_skips_when_theme_file_is_missing(
    tmp_path: Path, tool_bin: Path
) -> None:
    log = tmp_path / "calls.log"
    _fake_tool(tool_bin, "plymouth-set-default-theme", log)
    env = _hook_env(tmp_path, tool_bin)
    (tmp_path / "themes" / "lithos" / "lithos.plymouth").unlink()

    result = _run_script(PLYMOUTH_SCRIPT, [], env=env)
    assert result.returncode == 0, result.stderr
    assert not log.exists()


def test_systemd_boot_updates_existing_mounted_installation(
    tmp_path: Path, tool_bin: Path
) -> None:
    log = tmp_path / "bootctl.log"
    esp = tmp_path / "efi"
    binary = esp / "EFI" / "systemd" / "systemd-bootx64.efi"
    binary.parent.mkdir(parents=True)
    binary.write_bytes(b"boot")
    _write_bootctl(tool_bin, log, esp_path=str(esp))
    _write_mountpoint(tool_bin, exit_code=0)
    env = os.environ.copy()
    env["PATH"] = f"{tool_bin}:{env.get('PATH', '/usr/bin:/bin')}"

    result = _run_script(BOOT_SCRIPT, [], env=env)
    assert result.returncode == 0, result.stderr
    assert result.stdout == ""
    assert result.stderr == ""
    assert log.read_text(encoding="utf-8").splitlines() == [
        "--print-esp-path",
        "--variables=no --graceful update",
    ]


def test_systemd_boot_skips_when_esp_is_not_mounted(
    tmp_path: Path, tool_bin: Path
) -> None:
    log = tmp_path / "bootctl.log"
    esp = tmp_path / "efi"
    binary = esp / "EFI" / "systemd" / "systemd-bootx64.efi"
    binary.parent.mkdir(parents=True)
    binary.write_bytes(b"boot")
    _write_bootctl(tool_bin, log, esp_path=str(esp))
    _write_mountpoint(tool_bin, exit_code=1)
    env = os.environ.copy()
    env["PATH"] = f"{tool_bin}:{env.get('PATH', '/usr/bin:/bin')}"

    result = _run_script(BOOT_SCRIPT, [], env=env)
    assert result.returncode == 0, result.stderr
    assert result.stdout == ""
    assert result.stderr == ""
    assert log.read_text(encoding="utf-8").splitlines() == ["--print-esp-path"]


def test_systemd_boot_skips_quietly_when_bootctl_reports_no_esp(
    tmp_path: Path, tool_bin: Path
) -> None:
    log = tmp_path / "bootctl.log"
    _write_bootctl(tool_bin, log, esp_path=None, print_exit=1)
    env = os.environ.copy()
    env["PATH"] = f"{tool_bin}:{env.get('PATH', '/usr/bin:/bin')}"

    result = _run_script(BOOT_SCRIPT, [], env=env)
    assert result.returncode == 0, result.stderr
    assert result.stdout == ""
    assert result.stderr == ""
    assert log.read_text(encoding="utf-8").splitlines() == ["--print-esp-path"]


def test_systemd_boot_skips_when_bootloader_not_on_esp(
    tmp_path: Path, tool_bin: Path
) -> None:
    log = tmp_path / "bootctl.log"
    _write_bootctl(tool_bin, log, esp_path=str(tmp_path / "empty-esp"))
    _write_mountpoint(tool_bin, exit_code=0)
    env = os.environ.copy()
    env["PATH"] = f"{tool_bin}:{env.get('PATH', '/usr/bin:/bin')}"

    result = _run_script(BOOT_SCRIPT, [], env=env)
    assert result.returncode == 0, result.stderr
    assert result.stdout == ""
    assert result.stderr == ""
    assert log.read_text(encoding="utf-8").splitlines() == ["--print-esp-path"]


def test_systemd_boot_update_failure_still_exits_zero(
    tmp_path: Path, tool_bin: Path
) -> None:
    log = tmp_path / "bootctl.log"
    esp = tmp_path / "efi"
    binary = esp / "EFI" / "systemd" / "systemd-bootx64.efi"
    binary.parent.mkdir(parents=True)
    binary.write_bytes(b"boot")
    _write_bootctl(tool_bin, log, esp_path=str(esp), update_exit=1)
    _write_mountpoint(tool_bin, exit_code=0)
    env = os.environ.copy()
    env["PATH"] = f"{tool_bin}:{env.get('PATH', '/usr/bin:/bin')}"

    result = _run_script(BOOT_SCRIPT, [], env=env)
    assert result.returncode == 0, result.stderr
    assert result.stdout == ""
    assert result.stderr == (
        f"lithos-systemd-boot: warning: failed to refresh systemd-boot on {esp}; "
        "continuing.\n"
    )
    assert log.read_text(encoding="utf-8").splitlines() == [
        "--print-esp-path",
        "--variables=no --graceful update",
    ]


def test_systemd_boot_skips_when_bootctl_is_absent(tmp_path: Path) -> None:
    empty_bin = tmp_path / "empty-bin"
    empty_bin.mkdir()
    env = os.environ.copy()
    env["PATH"] = str(empty_bin)
    result = _run_script(BOOT_SCRIPT, [], env=env)
    assert result.returncode == 0, result.stderr
    assert result.stdout == ""
    assert result.stderr == ""
