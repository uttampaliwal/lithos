# SPDX-License-Identifier: GPL-3.0-only
"""Offline tests for Calamares job wrappers and shipped installer configs."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest
from installer_test_support import (
    BOOT_SOURCE,
    LIVE_MACHINE_ID,
    LIVE_ROOT_HASH,
    LIVE_SSH_PUB,
    ROOT_SOURCE,
    FakeRunner,
    make_clean_target,
    make_live_target,
    make_options,
    make_verify_options,
    write_file,
)
from lithos_installer.cleanup import postinstall_main
from lithos_installer.errors import TargetCommandError
from lithos_installer.layout import StorageLayout
from lithos_installer.verify import verify_target

INSTALLER_DIR = Path(__file__).resolve().parents[2] / "installer" / "calamares"


def _load_module(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def postinstall_wrapper() -> ModuleType:
    return _load_module(
        "lithos_postinstall_wrapper",
        INSTALLER_DIR / "modules" / "lithos_postinstall" / "main.py",
    )


@pytest.fixture(scope="module")
def verify_wrapper() -> ModuleType:
    return _load_module(
        "lithos_verify_wrapper",
        INSTALLER_DIR / "modules" / "lithos_verify" / "main.py",
    )


def _layout_config(layout: StorageLayout) -> dict[str, object]:
    return {
        "filesystem": layout.filesystem.value,
        "bootloader": layout.bootloader.value,
        "firmware": layout.firmware.value,
        "boot_source": layout.boot_source,
        "root_source": layout.root_source,
        "encrypted": layout.encrypted,
        "luks_uuid": layout.luks_uuid,
        "crypttab_entries": [
            {
                "name": entry.name,
                "device": entry.device,
                "keyfile": entry.keyfile,
                "options": entry.options,
            }
            for entry in layout.crypttab_entries
        ],
    }


def _base_config(**overrides: object) -> dict[str, object]:
    config: dict[str, object] = {
        "mode": "offline",
        "live_machine_id": LIVE_MACHINE_ID,
        "live_root_hash": LIVE_ROOT_HASH,
        "live_ssh_public_keys": [LIVE_SSH_PUB],
        "layout": {
            "filesystem": "btrfs",
            "bootloader": "systemd-boot",
            "firmware": "uefi",
            "boot_source": BOOT_SOURCE,
            "root_source": ROOT_SOURCE,
            "encrypted": False,
        },
    }
    config.update(overrides)
    return config


class _FakeCalamares:
    def __init__(
        self,
        root: Path,
        config: dict[str, object] | None = None,
        *,
        username: object = None,
    ) -> None:
        self.job = SimpleNamespace(configuration=config if config is not None else {})
        storage = {"rootMountPoint": str(root)}
        if username is not None:
            storage["username"] = username
        self.globalstorage = SimpleNamespace(value=lambda key: storage.get(key))
        self.utils = _FakeUtils(root)


class _FakeUtils:
    def __init__(self, root: Path | None) -> None:
        self.root = root
        self.calls: list[list[str]] = []
        self.returncode = 0
        self.runner = FakeRunner(root) if root is not None else None

    def target_env_call(self, command: list[str]) -> int:
        self.calls.append(list(command))
        if self.runner is not None:
            result = self.runner.run(command, check=False)
            return result.returncode
        return self.returncode


def test_pretty_names_are_present(postinstall_wrapper, verify_wrapper):
    assert "Lithos" in postinstall_wrapper.pretty_name()
    assert "Lithos" in verify_wrapper.pretty_name()


def test_calamares_target_runner_calls_target_env_call(postinstall_wrapper):
    fake = SimpleNamespace(utils=_FakeUtils(None))
    runner = postinstall_wrapper.CalamaresTargetRunner(fake)
    result = runner.run(["systemctl", "enable", "firewalld.service"])
    assert result.returncode == 0
    assert result.args == ["systemctl", "enable", "firewalld.service"]
    assert fake.utils.calls == [["systemctl", "enable", "firewalld.service"]]

    fake.utils.returncode = 1
    with pytest.raises(TargetCommandError, match="returncode|failed") as exc_info:
        runner.run(["mkinitcpio", "-P"])
    assert exc_info.value.returncode == 1

    unchecked = runner.run(["mkinitcpio", "-P"], check=False)
    assert unchecked.returncode == 1


def test_postinstall_wrapper_cleans_and_verifies_target(
    tmp_path, monkeypatch, postinstall_wrapper
):
    root = tmp_path / "target"
    root.mkdir()
    make_live_target(root)
    fake = _FakeCalamares(root, _base_config())
    monkeypatch.setattr(postinstall_wrapper, "libcalamares", fake)

    assert postinstall_wrapper.run() is None
    assert fake.utils.calls[0] == [
        "pacman",
        "-Rns",
        "--noconfirm",
        "mkinitcpio-archiso",
    ]
    assert fake.utils.calls[-1] == ["mkinitcpio", "-P"]
    assert "bootctl" in [command[0] for command in fake.utils.calls]
    assert verify_target(make_verify_options(make_options(root))).ok


def test_postinstall_wrapper_uses_calamares_target_environment_for_commands(
    tmp_path, monkeypatch, postinstall_wrapper
):
    root = tmp_path / "target"
    root.mkdir()
    make_live_target(root)
    fake = _FakeCalamares(root, _base_config())
    monkeypatch.setattr(postinstall_wrapper, "libcalamares", fake)

    assert postinstall_wrapper.run() is None
    assert all(isinstance(arg, str) for call in fake.utils.calls for arg in call)
    assert fake.utils.runner.commands == fake.utils.calls


def test_postinstall_wrapper_uses_selected_username_from_config(
    tmp_path, monkeypatch, postinstall_wrapper
):
    root = tmp_path / "target"
    root.mkdir()
    make_live_target(root)
    fake = _FakeCalamares(root, _base_config(username="alice"))
    monkeypatch.setattr(postinstall_wrapper, "libcalamares", fake)

    assert postinstall_wrapper.run() is None


def test_postinstall_wrapper_treats_empty_globalstorage_username_as_unset(
    tmp_path, monkeypatch, postinstall_wrapper
):
    root = tmp_path / "target"
    root.mkdir()
    make_live_target(root)
    fake = _FakeCalamares(root, _base_config(username="alice"), username="")
    monkeypatch.setattr(postinstall_wrapper, "libcalamares", fake)

    assert postinstall_wrapper.run() is None
    assert "alice:x:1000:1000:Alice:/home/alice:/bin/bash" in (
        root / "etc/passwd"
    ).read_text(encoding="utf-8")


def test_postinstall_wrapper_prefers_globalstorage_username_and_fails_closed(
    tmp_path, monkeypatch, postinstall_wrapper
):
    root = tmp_path / "target"
    root.mkdir()
    make_live_target(root)
    fake = _FakeCalamares(root, _base_config(username="alice"), username="bob")
    monkeypatch.setattr(postinstall_wrapper, "libcalamares", fake)

    result = postinstall_wrapper.run()
    assert result is not None
    assert "post-install" in result[0].lower()
    assert "selected login account 'bob' is missing" in result[1]


def test_postinstall_wrapper_rejects_reserved_username_before_cleanup(
    tmp_path, monkeypatch, postinstall_wrapper
):
    root = tmp_path / "target"
    root.mkdir()
    make_live_target(root)
    fake = _FakeCalamares(root, _base_config(username="lithos"))
    monkeypatch.setattr(postinstall_wrapper, "libcalamares", fake)

    result = postinstall_wrapper.run()
    assert result is not None
    assert "post-install" in result[0].lower()
    assert "reserved account name" in result[1]
    assert (root / "etc/sudoers.d/lithos").is_file()

    fake = _FakeCalamares(root, _base_config(username="alice"), username="lithos")
    monkeypatch.setattr(postinstall_wrapper, "libcalamares", fake)
    result = postinstall_wrapper.run()
    assert result is not None
    assert "reserved account name" in result[1]
    assert (root / "etc/sudoers.d/lithos").is_file()


def test_postinstall_wrapper_returns_calamares_error_on_invalid_config(
    tmp_path, monkeypatch, postinstall_wrapper
):
    root = tmp_path / "target"
    root.mkdir()
    fake = _FakeCalamares(root, _base_config(mode="bogus"))
    monkeypatch.setattr(postinstall_wrapper, "libcalamares", fake)

    result = postinstall_wrapper.run()
    assert result is not None
    assert "post-install" in result[0].lower()
    assert "unsupported install mode" in result[1]


def test_postinstall_wrapper_rejects_missing_root_mount_point(
    monkeypatch, postinstall_wrapper
):
    fake = _FakeCalamares(
        Path("/unused"),
        _base_config(),
    )
    fake.globalstorage = SimpleNamespace(value=lambda _key: None)
    monkeypatch.setattr(postinstall_wrapper, "libcalamares", fake)

    result = postinstall_wrapper.run()
    assert result is not None
    assert "rootMountPoint" in result[1]


def test_postinstall_wrapper_requires_libcalamares(monkeypatch, postinstall_wrapper):
    monkeypatch.setattr(postinstall_wrapper, "libcalamares", None)
    result = postinstall_wrapper.run()
    assert result == ("libcalamares is unavailable", "Run inside Calamares")


def test_postinstall_wrapper_converts_runner_failure_to_error(
    tmp_path, monkeypatch, postinstall_wrapper
):
    root = tmp_path / "target"
    root.mkdir()
    make_live_target(root)
    fake = _FakeCalamares(root, _base_config())

    def fail(command: list[str]) -> int:
        fake.utils.calls.append(list(command))
        if command[0] == "systemctl":
            return 1
        return fake.utils.runner.run(command, check=False).returncode

    fake.utils.target_env_call = fail
    monkeypatch.setattr(postinstall_wrapper, "libcalamares", fake)

    result = postinstall_wrapper.run()
    assert result is not None
    assert "systemctl enable firewalld.service" in result[1]


def test_verify_wrapper_passes_clean_target(tmp_path, monkeypatch, verify_wrapper):
    root, options, _runner = make_clean_target(tmp_path)
    config = _base_config(
        layout=_layout_config(options.layout),
        ssh_server=False,
    )
    fake = _FakeCalamares(root, config)
    monkeypatch.setattr(verify_wrapper, "libcalamares", fake)
    assert verify_wrapper.run() is None


def test_verify_wrapper_uses_selected_username_and_fails_closed(
    tmp_path, monkeypatch, verify_wrapper
):
    root, options, _runner = make_clean_target(tmp_path, username="alice")
    config = _base_config(layout=_layout_config(options.layout))
    fake = _FakeCalamares(root, config, username="alice")
    monkeypatch.setattr(verify_wrapper, "libcalamares", fake)
    assert verify_wrapper.run() is None

    fake = _FakeCalamares(
        root, _base_config(username="alice", layout=_layout_config(options.layout))
    )
    monkeypatch.setattr(verify_wrapper, "libcalamares", fake)
    assert verify_wrapper.run() is None

    fake = _FakeCalamares(
        root,
        _base_config(username="alice", layout=_layout_config(options.layout)),
        username="",
    )
    monkeypatch.setattr(verify_wrapper, "libcalamares", fake)
    assert verify_wrapper.run() is None

    fake = _FakeCalamares(
        root,
        _base_config(username="alice", layout=_layout_config(options.layout)),
        username="bob",
    )
    monkeypatch.setattr(verify_wrapper, "libcalamares", fake)
    result = verify_wrapper.run()
    assert result is not None
    assert "target verification failed" in result[0].lower()
    assert "selected login account 'bob' is missing" in result[1]

    fake = _FakeCalamares(
        root, _base_config(username="lithos", layout=_layout_config(options.layout))
    )
    monkeypatch.setattr(verify_wrapper, "libcalamares", fake)
    result = verify_wrapper.run()
    assert result is not None
    assert "reserved account name" in result[1]

    fake = _FakeCalamares(
        root,
        _base_config(username="alice", layout=_layout_config(options.layout)),
        username=42,
    )
    monkeypatch.setattr(verify_wrapper, "libcalamares", fake)
    result = verify_wrapper.run()
    assert result is not None
    assert "username must be a string" in result[1]


def test_verify_wrapper_reports_target_failures(tmp_path, monkeypatch, verify_wrapper):
    root, options, _runner = make_clean_target(tmp_path)
    write_file(
        root,
        "/etc/sudoers.d/99-test",
        "%wheel ALL=(ALL:ALL) NOPASSWD: ALL\n",
        mode=0o440,
    )
    fake = _FakeCalamares(
        root,
        _base_config(layout=_layout_config(options.layout)),
    )
    monkeypatch.setattr(verify_wrapper, "libcalamares", fake)

    result = verify_wrapper.run()
    assert result is not None
    assert "target verification failed" in result[0].lower()
    assert "active NOPASSWD rule is forbidden" in result[1]


def test_verify_wrapper_rejects_invalid_config_and_missing_root(
    tmp_path, monkeypatch, verify_wrapper
):
    fake = _FakeCalamares(tmp_path, _base_config(layout="not-a-mapping"))
    monkeypatch.setattr(verify_wrapper, "libcalamares", fake)
    result = verify_wrapper.run()
    assert result is not None
    assert "layout must be a mapping" in result[1]

    fake.globalstorage = SimpleNamespace(value=lambda _key: None)
    result = verify_wrapper.run()
    assert result is not None
    assert "rootMountPoint" in result[1]


def test_verify_wrapper_requires_libcalamares(monkeypatch, verify_wrapper):
    monkeypatch.setattr(verify_wrapper, "libcalamares", None)
    assert verify_wrapper.run() == (
        "libcalamares is unavailable",
        "Run inside Calamares",
    )


def test_postinstall_cli_rejects_bad_target_without_root(tmp_path, capsys):
    result = postinstall_main(
        [
            "--target",
            str(tmp_path / "missing"),
            "--filesystem",
            "btrfs",
            "--bootloader",
            "systemd-boot",
            "--firmware",
            "uefi",
            "--boot-source",
            BOOT_SOURCE,
            "--root-source",
            ROOT_SOURCE,
        ]
    )
    assert result == 1
    assert "missing or not a directory" in capsys.readouterr().err


def test_postinstall_cli_rejects_reserved_username(tmp_path, capsys):
    result = postinstall_main(
        [
            "--target",
            str(tmp_path / "missing"),
            "--filesystem",
            "btrfs",
            "--bootloader",
            "systemd-boot",
            "--firmware",
            "uefi",
            "--boot-source",
            BOOT_SOURCE,
            "--root-source",
            ROOT_SOURCE,
            "--username",
            "lithos",
        ]
    )
    assert result == 1
    assert "reserved account name" in capsys.readouterr().err


def test_installer_module_descriptors_and_settings_shape():
    settings = (INSTALLER_DIR / "settings.conf").read_text(encoding="utf-8")
    assert "branding: lithos" in settings
    assert "modules-search: [ local ]" in settings
    exec_section = settings.split("- exec:", 1)[1].split("- show:", 1)[0]
    assert exec_section.index("- removeuser") < exec_section.index("- users")
    assert exec_section.index("- users") < exec_section.index("- lithos_postinstall")
    assert exec_section.index("- bootloader") < exec_section.index(
        "- lithos_postinstall"
    )
    assert exec_section.index("- lithos_postinstall") < exec_section.index(
        "- lithos_verify"
    )
    assert exec_section.index("- lithos_verify") < exec_section.index("- umount")

    for name in ("lithos_postinstall", "lithos_verify"):
        module_dir = INSTALLER_DIR / "modules" / name
        desc = (module_dir / "module.desc").read_text(encoding="utf-8")
        assert 'type: "job"' in desc
        assert f'name: "{name}"' in desc
        assert 'interface: "python"' in desc
        assert 'script: "main.py"' in desc
        assert (module_dir / "main.py").is_file()

    branding_dir = INSTALLER_DIR / "branding" / "lithos"
    branding = (branding_dir / "branding.desc").read_text(encoding="utf-8")
    assert "componentName: lithos" in branding
    for asset in (
        "lithos-icon-32.png",
        "lithos-icon-256.png",
        "lithos-wallpaper-1920x1080.png",
    ):
        link = branding_dir / asset
        assert link.is_symlink()
        assert link.resolve().is_file()
        assert link.resolve().is_relative_to(
            INSTALLER_DIR.parents[1] / "packages" / "lithos-branding"
        )


def test_installer_yaml_files_parse_when_pyyaml_available():
    yaml = pytest.importorskip("yaml")
    paths = [
        INSTALLER_DIR / "settings.conf",
        INSTALLER_DIR / "modules" / "users.conf",
        INSTALLER_DIR / "modules" / "removeuser.conf",
        INSTALLER_DIR / "modules" / "lithos_postinstall" / "module.desc",
        INSTALLER_DIR / "modules" / "lithos_verify" / "module.desc",
        INSTALLER_DIR / "branding" / "lithos" / "branding.desc",
    ]
    parsed = {
        str(path.relative_to(INSTALLER_DIR)): yaml.safe_load(
            path.read_text(encoding="utf-8")
        )
        for path in paths
    }
    settings = parsed["settings.conf"]
    assert settings["branding"] == "lithos"
    exec_modules = settings["sequence"][1]["exec"]
    assert exec_modules.index("removeuser") < exec_modules.index("users")
    users_conf = parsed["modules/users.conf"]
    assert users_conf["user"]["forbidden_names"] == ["root", "lithos"]
    assert users_conf["user"]["shell"] == "/bin/bash"
    assert users_conf["sudoersGroup"] == "wheel"
    assert users_conf["sudoersConfigureWithGroup"] is True
    assert users_conf["autologinGroup"] == "autologin"
    assert users_conf["doAutologin"] is False
    assert users_conf["setRootPassword"] is False
    assert parsed["modules/removeuser.conf"]["username"] == "lithos"
    assert parsed["modules/lithos_postinstall/module.desc"]["name"] == (
        "lithos_postinstall"
    )
    assert parsed["modules/lithos_verify/module.desc"]["name"] == "lithos_verify"
    assert parsed["branding/lithos/branding.desc"]["componentName"] == "lithos"
    assert parsed["branding/lithos/branding.desc"]["strings"]["productName"] == (
        "Lithos Linux"
    )
