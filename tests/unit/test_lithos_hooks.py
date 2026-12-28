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
    env["LITHOS_MKINITCPIO_PRESET_DIR"] = str(tmp_path / "mkinitcpio.d")
    (tmp_path / "themes" / "lithos").mkdir(parents=True)
    (tmp_path / "themes" / "lithos" / "lithos.plymouth").write_text(
        "[Plymouth Theme]\nName=Lithos\n", encoding="utf-8"
    )
    return env


def _add_preset(tmp_path: Path) -> None:
    preset_dir = tmp_path / "mkinitcpio.d"
    preset_dir.mkdir(exist_ok=True)
    (preset_dir / "linux.preset").write_text("PRESETS=('default')\n", encoding="utf-8")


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


def test_plymouth_install_selects_theme_and_rebuilds_when_presets_and_mkinitcpio_exist(
    tmp_path: Path, tool_bin: Path
) -> None:
    log = tmp_path / "calls.log"
    _fake_tool(tool_bin, "plymouth-set-default-theme", log)
    _fake_tool(tool_bin, "mkinitcpio", log)
    env = _hook_env(tmp_path, tool_bin)
    _add_preset(tmp_path)

    result = _run_script(PLYMOUTH_SCRIPT, [], env=env)
    assert result.returncode == 0, result.stderr
    assert log.read_text(encoding="utf-8").splitlines() == ["-R lithos"]


def test_plymouth_install_without_presets_only_writes_configuration(
    tmp_path: Path, tool_bin: Path
) -> None:
    log = tmp_path / "calls.log"
    _fake_tool(tool_bin, "plymouth-set-default-theme", log)
    _fake_tool(tool_bin, "mkinitcpio", log)
    env = _hook_env(tmp_path, tool_bin)

    result = _run_script(PLYMOUTH_SCRIPT, [], env=env)
    assert result.returncode == 0, result.stderr
    assert log.read_text(encoding="utf-8").splitlines() == ["lithos"]


def test_plymouth_install_with_presets_but_no_mkinitcpio_only_writes_configuration(
    tmp_path: Path, tool_bin: Path
) -> None:
    log = tmp_path / "calls.log"
    _fake_tool(tool_bin, "plymouth-set-default-theme", log)
    env = _hook_env(tmp_path, tool_bin)
    # Exclude host /usr/bin so mkinitcpio cannot be discovered accidentally.
    env["PATH"] = str(tool_bin)
    _add_preset(tmp_path)

    result = _run_script(PLYMOUTH_SCRIPT, [], env=env)
    assert result.returncode == 0, result.stderr
    assert log.read_text(encoding="utf-8").splitlines() == ["lithos"]


def test_plymouth_preserves_explicit_other_theme(
    tmp_path: Path, tool_bin: Path
) -> None:
    log = tmp_path / "calls.log"
    _fake_tool(tool_bin, "plymouth-set-default-theme", log)
    _fake_tool(tool_bin, "mkinitcpio", log)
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


def test_plymouth_refreshes_selected_lithos_theme(
    tmp_path: Path, tool_bin: Path
) -> None:
    log = tmp_path / "calls.log"
    _fake_tool(tool_bin, "plymouth-set-default-theme", log)
    _fake_tool(tool_bin, "mkinitcpio", log)
    env = _hook_env(tmp_path, tool_bin)
    (tmp_path / "plymouthd.conf").write_text(
        "[Daemon]\nTheme=lithos # custom comment\nShowDelay=0\n", encoding="utf-8"
    )
    _add_preset(tmp_path)

    result = _run_script(PLYMOUTH_SCRIPT, [], env=env)
    assert result.returncode == 0, result.stderr
    assert log.read_text(encoding="utf-8").splitlines() == ["-R lithos"]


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


def test_systemd_boot_updates_existing_installation(
    tmp_path: Path, tool_bin: Path
) -> None:
    log = tmp_path / "bootctl.log"
    esp = tmp_path / "efi"
    binary = esp / "EFI" / "systemd" / "systemd-bootx64.efi"
    binary.parent.mkdir(parents=True)
    binary.write_bytes(b"boot")
    _write_executable(
        tool_bin / "bootctl",
        f"""#!/bin/sh
printf '%s\\n' "$*" >> {log}
if [ "$1" = "--print-esp-path" ]; then
    printf '%s\\n' "{esp}"
fi
""",
    )
    env = os.environ.copy()
    env["PATH"] = f"{tool_bin}:{env.get('PATH', '/usr/bin:/bin')}"

    result = _run_script(BOOT_SCRIPT, [], env=env)
    assert result.returncode == 0, result.stderr
    assert log.read_text(encoding="utf-8").splitlines() == [
        "--print-esp-path",
        "--variables=no --graceful update",
    ]


def test_systemd_boot_skips_when_bootloader_not_on_esp(
    tmp_path: Path, tool_bin: Path
) -> None:
    log = tmp_path / "bootctl.log"
    _write_executable(
        tool_bin / "bootctl",
        f"""#!/bin/sh
printf '%s\\n' "$*" >> {log}
if [ "$1" = "--print-esp-path" ]; then
    printf '%s\\n' "{tmp_path / "empty-esp"}"
fi
""",
    )
    env = os.environ.copy()
    env["PATH"] = f"{tool_bin}:{env.get('PATH', '/usr/bin:/bin')}"

    result = _run_script(BOOT_SCRIPT, [], env=env)
    assert result.returncode == 0, result.stderr
    assert log.read_text(encoding="utf-8").splitlines() == ["--print-esp-path"]


def test_systemd_boot_skips_when_bootctl_is_absent(tmp_path: Path) -> None:
    env = os.environ.copy()
    env["PATH"] = str(tmp_path / "empty-bin")
    result = _run_script(BOOT_SCRIPT, [], env=env)
    assert result.returncode == 0, result.stderr
