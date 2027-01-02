# SPDX-License-Identifier: GPL-3.0-only
"""Offline fail-closed verifier tests covering every rejection class."""

from __future__ import annotations

from pathlib import Path

import pytest
from installer_test_support import (
    ALICE_HASH,
    LIVE_MACHINE_ID,
    LIVE_ROOT_HASH,
    LIVE_SSH_PUB,
    LUKS_UUID,
    ROOT_SOURCE,
    make_clean_target,
    make_layout,
    make_options,
    make_verify_options,
    write_file,
)
from lithos_installer.layout import Bootloader, CrypttabEntry, Filesystem
from lithos_installer.verify import verify_main, verify_target


def _clean(tmp_path: Path, **kwargs):
    return make_clean_target(tmp_path, **kwargs)


def _verify(root: Path, options, **overrides):
    return verify_target(make_verify_options(options, **overrides))


def _assert_failure(root: Path, options, needle: str, **overrides) -> None:
    report = _verify(root, options, **overrides)
    assert not report.ok, f"expected failure containing {needle!r}, got success"
    assert any(needle in failure for failure in report.failures), report.format()


def _append(path: Path, text: str) -> None:
    path.write_text(path.read_text(encoding="utf-8") + text, encoding="utf-8")


def _replace(path: Path, old: str, new: str) -> None:
    mode = path.stat().st_mode & 0o777
    text = path.read_text(encoding="utf-8")
    assert old in text, f"{old!r} not found in {path}"
    path.unlink()
    path.write_text(text.replace(old, new), encoding="utf-8")
    path.chmod(mode)


def _remove_package(root: Path, name: str) -> None:
    local = root / "var/lib/pacman/local"
    for entry in list(local.iterdir()):
        desc = entry / "desc"
        if desc.is_file() and f"%NAME%\n{name}\n" in desc.read_text(encoding="utf-8"):
            for child in sorted(entry.rglob("*"), reverse=True):
                if child.is_file() or child.is_symlink():
                    child.unlink()
                elif child.is_dir():
                    child.rmdir()
            entry.rmdir()
            return
    raise AssertionError(f"package {name} not found in fixture DB")


def _update_package_files(root: Path, name: str, files: list[str]) -> None:
    local = root / "var/lib/pacman/local"
    for entry in local.iterdir():
        desc = entry / "desc"
        if desc.is_file() and f"%NAME%\n{name}\n" in desc.read_text(encoding="utf-8"):
            (entry / "files").write_text(
                "%FILES%\n" + "".join(f"{item}\n" for item in files),
                encoding="utf-8",
            )
            return
    raise AssertionError(f"package {name} not found")


def test_clean_target_passes_and_reports_success(tmp_path):
    root, options, _runner = _clean(tmp_path)
    report = _verify(root, options)
    assert report.ok, report.format()
    assert report.format() == "lithos_verify: all post-install checks passed"


def test_verify_rejects_missing_target_and_live_root(tmp_path):
    layout = make_layout()
    options = make_options(tmp_path / "missing", layout=layout)
    report = _verify(tmp_path / "missing", options)
    assert not report.ok
    assert "missing or not a directory" in report.failures[0]

    live = verify_target(make_verify_options(make_options(Path("/"))))
    assert not live.ok
    assert "refusing to verify the live root filesystem" in live.failures[0]


def test_verify_rejects_nopasswd_and_missing_wheel_rule(tmp_path):
    root, options, _runner = _clean(tmp_path)
    write_file(
        root,
        "/etc/sudoers.d/99-test",
        "%wheel ALL=(ALL:ALL) NOPASSWD: ALL\n",
        mode=0o440,
    )
    _assert_failure(root, options, "active NOPASSWD rule is forbidden")

    root2, options2, _ = _clean(tmp_path / "second-case")
    _replace(
        root2 / "etc/sudoers.d/10-lithos-wheel",
        "%wheel ALL=(ALL:ALL) ALL\n",
        "# %wheel removed\n",
    )
    _assert_failure(root2, options2, "no active password-required")


def test_verify_ignores_commented_nopasswd(tmp_path):
    root, options, _runner = _clean(tmp_path)
    write_file(
        root,
        "/etc/sudoers.d/99-comment",
        "# NOPASSWD is forbidden here\n",
        mode=0o440,
    )
    assert _verify(root, options).ok


def test_verify_rejects_live_sudoers_dropin_and_missing_sudoers(tmp_path):
    root, options, _runner = _clean(tmp_path)
    write_file(root, "/etc/sudoers.d/lithos", "%wheel ALL=(ALL:ALL) ALL\n")
    _assert_failure(root, options, "live sudoers drop-in /etc/sudoers.d/lithos")

    (root / "etc/sudoers").unlink()
    _assert_failure(root, options, "missing target /etc/sudoers")


def test_verify_rejects_live_user_group_home_and_root_hash(tmp_path):
    root, options, _runner = _clean(tmp_path)
    _append(
        root / "etc/passwd",
        "lithos:x:1000:1000:Lithos:/home/lithos:/bin/bash\n",
    )
    _assert_failure(root, options, "still contains live user/group 'lithos'")

    root2, options2, _ = _clean(tmp_path / "group-case")
    _replace(root2 / "etc/group", "wheel:x:10:alice", "wheel:x:10:alice,lithos")
    _assert_failure(root2, options2, "still lists 'lithos' as a member")

    root3, options3, _ = _clean(tmp_path / "home-case")
    (root3 / "home/lithos").mkdir()
    _assert_failure(root3, options3, "live home directory /home/lithos")

    root4, options4, _ = _clean(tmp_path / "fmt-case")
    _replace(
        root4 / "etc/shadow",
        "root:!:",
        f"root:{LIVE_ROOT_HASH}:",
    )
    _assert_failure(root4, options4, "still equals the live ISO hash")


def test_verify_rejects_invalid_root_hash_and_invalid_users(tmp_path):
    root, options, _runner = _clean(tmp_path)
    _replace(root / "etc/shadow", "root:!:", "root:plaintext:")
    _assert_failure(root, options, "neither locked nor a crypt hash")

    root2, options2, _ = _clean(tmp_path / "empty-root-case")
    _replace(root2 / "etc/shadow", "root:!:", "root::")
    _assert_failure(root2, options2, "root password hash is empty")

    root3, options3, _ = _clean(tmp_path / "locked-alice-case")
    _replace(root3 / "etc/shadow", "alice:$6$user$ALICEHASH:", "alice:!:")
    _assert_failure(root3, options3, "lacks an active password entry")

    root4, options4, _ = _clean(tmp_path / "no-user-case")
    _replace(
        root4 / "etc/passwd",
        "alice:x:1000:1000:Alice:/home/alice:/bin/bash\n",
        "",
    )
    _assert_failure(root4, options4, "no valid user-created login account found")

    root5, options5, _ = _clean(tmp_path / "malformed-case")
    _append(root5 / "etc/passwd", "broken:line\n")
    _assert_failure(root5, options5, "malformed line")


def test_verify_rejects_missing_shadow_and_malformed_accounts(tmp_path):
    root, options, _runner = _clean(tmp_path)
    (root / "etc/shadow").unlink()
    _assert_failure(root, options, "missing target /etc/shadow")


def test_verify_enforces_selected_username_passwd_contract(tmp_path):
    root, options, _runner = _clean(tmp_path, username="alice")
    report = _verify(root, options)
    assert report.ok, report.format()

    root2, options2, _ = _clean(tmp_path / "missing-selected-case")
    _assert_failure(
        root2, options2, "selected login account 'bob' is missing", username="bob"
    )

    root3, options3, _ = _clean(tmp_path / "missing-passwd-case", username="alice")
    _replace(
        root3 / "etc/passwd",
        "alice:x:1000:1000:Alice:/home/alice:/bin/bash\n",
        "",
    )
    _assert_failure(root3, options3, "selected login account 'alice' is missing")

    root4, options4, _ = _clean(tmp_path / "duplicate-passwd-case", username="alice")
    _append(
        root4 / "etc/passwd",
        "alice:x:1001:1001:Alice:/home/alice:/bin/bash\n",
    )
    _assert_failure(root4, options4, "selected login account 'alice' is duplicated")

    root5, options5, _ = _clean(tmp_path / "bad-uid-case", username="alice")
    _replace(root5 / "etc/passwd", "alice:x:1000:", "alice:x:abc:")
    _assert_failure(root5, options5, "has a non-numeric UID")

    root6, options6, _ = _clean(tmp_path / "low-uid-case", username="alice")
    _replace(root6 / "etc/passwd", "alice:x:1000:", "alice:x:999:")
    _assert_failure(root6, options6, "has out-of-range UID 999")

    root7, options7, _ = _clean(tmp_path / "high-uid-case", username="alice")
    _replace(root7 / "etc/passwd", "alice:x:1000:", "alice:x:65534:")
    _assert_failure(root7, options7, "has out-of-range UID 65534")

    root8, options8, _ = _clean(tmp_path / "shell-case", username="alice")
    _replace(
        root8 / "etc/passwd",
        ":/home/alice:/bin/bash",
        ":/home/alice:/usr/sbin/nologin",
    )
    _assert_failure(root8, options8, "has non-login shell '/usr/sbin/nologin'")

    root9, options9, _ = _clean(tmp_path / "home-mismatch-case", username="alice")
    _replace(
        root9 / "etc/passwd",
        ":/home/alice:/bin/bash",
        ":/home/other:/bin/bash",
    )
    _assert_failure(
        root9,
        options9,
        "has home '/home/other', expected '/home/alice'",
    )

    root10, options10, _ = _clean(tmp_path / "missing-home-case", username="alice")
    (root10 / "home/alice").rmdir()
    _assert_failure(
        root10,
        options10,
        "selected login home directory /home/alice is missing or invalid",
    )

    root11, options11, _ = _clean(tmp_path / "symlink-home-case", username="alice")
    (root11 / "home/alice").rmdir()
    (root11 / "home/alice-real").mkdir()
    (root11 / "home/alice").symlink_to("alice-real")
    _assert_failure(
        root11,
        options11,
        "selected login home directory /home/alice is missing or invalid",
    )


def test_verify_enforces_selected_username_shadow_contract(tmp_path):
    root, options, _runner = _clean(tmp_path / "missing-shadow-case", username="alice")
    _replace(
        root / "etc/shadow",
        f"alice:{ALICE_HASH}:20000:0:99999:7:::\n",
        "",
    )
    _assert_failure(root, options, "selected login account 'alice' is missing")

    root2, options2, _ = _clean(tmp_path / "duplicate-shadow-case", username="alice")
    _append(
        root2 / "etc/shadow",
        f"alice:{ALICE_HASH}:20000:0:99999:7:::\n",
    )
    _assert_failure(root2, options2, "selected login account 'alice' is duplicated")

    root3, options3, _ = _clean(tmp_path / "locked-shadow-case", username="alice")
    _replace(root3 / "etc/shadow", f"alice:{ALICE_HASH}:", "alice:!:")
    _assert_failure(
        root3,
        options3,
        "selected login account 'alice' lacks an active password entry",
    )

    root4, options4, _ = _clean(tmp_path / "empty-shadow-case", username="alice")
    _replace(root4 / "etc/shadow", f"alice:{ALICE_HASH}:", "alice::")
    _assert_failure(
        root4,
        options4,
        "selected login account 'alice' lacks an active password entry",
    )


def test_verify_enforces_selected_username_wheel_membership(tmp_path):
    root, options, _ = _clean(tmp_path / "missing-group-member", username="alice")
    _replace(root / "etc/group", "wheel:x:10:alice", "wheel:x:10:")
    _assert_failure(
        root,
        options,
        "/etc/group: selected login account 'alice' is not a member of the wheel group",
    )

    root2, options2, _ = _clean(tmp_path / "missing-gshadow-member", username="alice")
    _replace(root2 / "etc/gshadow", "wheel:!::alice", "wheel:!::")
    _assert_failure(
        root2,
        options2,
        "/etc/gshadow: selected login account 'alice' is not a member of the wheel group",
    )

    root3, options3, _ = _clean(tmp_path / "missing-wheel-group", username="alice")
    _replace(root3 / "etc/group", "wheel:x:10:alice\n", "")
    _assert_failure(root3, options3, "/etc/group is missing the wheel group")

    root4, options4, _ = _clean(tmp_path / "missing-wheel-gshadow", username="alice")
    _replace(root4 / "etc/gshadow", "wheel:!::alice\n", "")
    _assert_failure(root4, options4, "/etc/gshadow is missing the wheel group")

    root5, options5, _ = _clean(tmp_path / "duplicate-wheel-group", username="alice")
    _append(root5 / "etc/group", "wheel:x:11:alice\n")
    _assert_failure(root5, options5, "/etc/group has duplicate wheel group entries")

    root6, options6, _ = _clean(tmp_path / "duplicate-wheel-gshadow", username="alice")
    _append(root6 / "etc/gshadow", "wheel:!::alice\n")
    _assert_failure(root6, options6, "/etc/gshadow has duplicate wheel group entries")

    root7, options7, _ = _clean(tmp_path / "wheel-mismatch", username="alice")
    _replace(root7 / "etc/group", "wheel:x:10:alice", "wheel:x:10:alice,bob")
    _assert_failure(
        root7,
        options7,
        "/etc/group and /etc/gshadow disagree on wheel group members",
    )


def test_verify_rejects_live_pacman_init_units_and_missing_keyring(tmp_path):
    root, options, _runner = _clean(tmp_path)
    write_file(root, "/etc/systemd/system/pacman-init.service", "[Unit]\n")
    _assert_failure(root, options, "live unit /etc/systemd/system/pacman-init.service")

    root2, options2, _ = _clean(tmp_path / "mount-case")
    write_file(root2, "/etc/systemd/system/etc-pacman.d-gnupg.mount", "[Mount]\n")
    _assert_failure(
        root2, options2, "live unit /etc/systemd/system/etc-pacman.d-gnupg.mount"
    )

    root3, options3, _ = _clean(tmp_path / "link-case")
    root3.joinpath("etc/systemd/system/multi-user.target.wants").mkdir(
        parents=True, exist_ok=True
    )
    (
        root3 / "etc/systemd/system/multi-user.target.wants/pacman-init.service"
    ).symlink_to("/etc/systemd/system/pacman-init.service")
    _assert_failure(root3, options3, "live unit enablement")

    root4, options4, _ = _clean(tmp_path / "pubring-case")
    (root4 / "etc/pacman.d/gnupg/pubring.gpg").unlink()
    _assert_failure(root4, options4, "has no initialized pubring")

    root5, options5, _ = _clean(tmp_path / "trustdb-case")
    (root5 / "etc/pacman.d/gnupg/trustdb.gpg").unlink()
    _assert_failure(root5, options5, "missing trustdb.gpg")

    root6, options6, _ = _clean(tmp_path / "tmpfs-case")
    _append(
        root6 / "etc/fstab",
        "tmpfs\t/etc/pacman.d/gnupg\ttmpfs\tmode=0755\t0\t0\n",
    )
    _assert_failure(root6, options6, "still mounts live tmpfs")


def test_verify_rejects_live_sddm_overlay_hint_and_autologin(tmp_path):
    root, options, _runner = _clean(tmp_path)
    write_file(
        root,
        "/usr/share/sddm/themes/lithos/theme.conf.user",
        "[General]\nshowLiveHint=true\n",
    )
    _assert_failure(root, options, "live SDDM overlay")

    root2, options2, _ = _clean(tmp_path / "hint-case")
    write_file(root2, "/etc/sddm.conf.d/90-live.conf", "[General]\nshowLiveHint=true\n")
    _assert_failure(root2, options2, "live SDDM credential hint")

    root3, options3, _ = _clean(tmp_path / "autologin-case")
    write_file(root3, "/etc/sddm.conf.d/90-auto.conf", "[Autologin]\nUser=lithos\n")
    _assert_failure(root3, options3, "live-user autologin")


def test_verify_rejects_archiso_hooks_package_and_missing_initramfs(tmp_path):
    root, options, _runner = _clean(tmp_path)
    _replace(
        root / "etc/mkinitcpio.conf",
        "HOOKS=(",
        "HOOKS=(archiso ",
    )
    _assert_failure(root, options, "archiso hook reference is forbidden")

    root2, options2, _ = _clean(tmp_path / "dropin-case")
    write_file(
        root2,
        "/etc/mkinitcpio.conf.d/10-archiso.conf",
        "HOOKS=(base udev archiso_loop_mnt)\n",
    )
    _assert_failure(root2, options2, "archiso hook reference is forbidden")

    root3, options3, _ = _clean(tmp_path / "preset-case")
    write_file(
        root3,
        "/etc/mkinitcpio.d/archiso.preset",
        'ALL_config="/etc/mkinitcpio.conf"\nHOOKS=(archiso)\n',
    )
    _assert_failure(root3, options3, "archiso hook reference is forbidden")

    root4, options4, _ = _clean(tmp_path / "pkg-case")
    local = root4 / "var/lib/pacman/local"
    live_entry = next(
        entry
        for entry in local.iterdir()
        if (entry / "desc").is_file()
        and "%NAME%\nlinux" in (entry / "desc").read_text(encoding="utf-8")
    )
    archiso = local / "mkinitcpio-archiso-71-1"
    archiso.mkdir()
    (archiso / "desc").write_text(
        "%NAME%\nmkinitcpio-archiso\n%VERSION%\n71-1\n", encoding="utf-8"
    )
    (archiso / "files").write_text("%FILES%\n", encoding="utf-8")
    assert live_entry.is_dir()
    _assert_failure(root4, options4, "still contains mkinitcpio-archiso")

    root5, options5, _ = _clean(tmp_path / "initramfs-case")
    (root5 / "boot/initramfs-linux.img").unlink()
    _assert_failure(root5, options5, "missing non-empty initramfs image")

    root6, options6, _ = _clean(tmp_path / "empty-initramfs-case")
    (root6 / "boot/initramfs-linux.img").write_bytes(b"")
    _assert_failure(root6, options6, "missing non-empty initramfs image")

    root7, options7, _ = _clean(tmp_path / "no-kernel-case")
    _remove_package(root7, "linux")
    _assert_failure(root7, options7, "no installed kernel package found")


def test_verify_rejects_invalid_hooks_pairings(tmp_path):
    root, options, _runner = _clean(tmp_path)
    _replace(
        root / "etc/mkinitcpio.conf",
        "HOOKS=(",
        "HOOKS=(udev sd-encrypt ",
    )
    _assert_failure(root, options, "pair udev with sd-encrypt")

    root2, options2, _ = _clean(tmp_path / "legacy-encrypt-case")
    _replace(root2 / "etc/mkinitcpio.conf", "HOOKS=(", "HOOKS=(encrypt ")
    _assert_failure(root2, options2, "mix legacy encrypt with systemd hooks")

    root3, options3, _ = _clean(tmp_path / "no-systemd-case")
    _replace(root3 / "etc/mkinitcpio.conf", "systemd ", "")
    _assert_failure(root3, options3, "must include the systemd hook")

    root4, options4, _ = _clean(tmp_path / "no-hooks-case")
    (root4 / "etc/mkinitcpio.conf").write_text("MODULES=()\n", encoding="utf-8")
    _assert_failure(root4, options4, "no active HOOKS")


def test_verify_enforces_encryption_hook_requirements(tmp_path):
    root, options, _runner = _clean(tmp_path, layout=make_layout(encrypted=True))
    _replace(root / "etc/mkinitcpio.conf", " sd-encrypt ", " ")
    _assert_failure(root, options, "encrypted install requires sd-encrypt")

    root2, options2, _ = _clean(
        tmp_path / "udev-encrypted-case", layout=make_layout(encrypted=True)
    )
    _replace(root2 / "etc/mkinitcpio.conf", "HOOKS=(", "HOOKS=(udev ")
    _assert_failure(root2, options2, "encrypted install must not use the udev hook")

    root3, options3, _ = _clean(tmp_path / "sd-encrypt-unencrypted-case")
    _replace(root3 / "etc/mkinitcpio.conf", "HOOKS=(", "HOOKS=(sd-encrypt ")
    _assert_failure(root3, options3, "unexpectedly include sd-encrypt")


def test_verify_rejects_invalid_duplicate_missing_or_live_machine_id(tmp_path):
    root, options, _runner = _clean(tmp_path)
    (root / "etc/machine-id").unlink()
    _assert_failure(root, options, "missing target /etc/machine-id")

    root2, options2, _ = _clean(tmp_path / "bad-id-case")
    write_file(root2, "/etc/machine-id", "NOT-A-VALID-ID\n", mode=0o444)
    _assert_failure(root2, options2, "32 lowercase hexadecimal")

    root3, options3, _ = _clean(tmp_path / "zero-id-case")
    write_file(root3, "/etc/machine-id", "0" * 32 + "\n", mode=0o444)
    _assert_failure(root3, options3, "must not be all zeros")

    root4, options4, _ = _clean(tmp_path / "multiline-id-case")
    write_file(
        root4,
        "/etc/machine-id",
        "11111111111111111111111111111111\n22222222222222222222222222222222\n",
        mode=0o444,
    )
    _assert_failure(root4, options4, "must contain exactly one line")

    root5, options5, _ = _clean(tmp_path / "cr-id-case")
    write_file(
        root5,
        "/etc/machine-id",
        "11111111111111111111111111111111\r\n",
        mode=0o444,
    )
    _assert_failure(root5, options5, "contains carriage returns")

    root6, options6, _ = _clean(tmp_path / "live-id-case")
    write_file(root6, "/etc/machine-id", LIVE_MACHINE_ID + "\n", mode=0o444)
    _assert_failure(root6, options6, "equals the live ISO machine-id")


def test_verify_checks_dbus_machine_id_matches_and_symlinks(tmp_path):
    root, options, _runner = _clean(tmp_path)
    write_file(
        root,
        "/var/lib/dbus/machine-id",
        "22222222222222222222222222222222\n",
    )
    _assert_failure(root, options, "does not match /etc/machine-id")

    root2, options2, _ = _clean(tmp_path / "symlink-id-case")
    dbus = root2 / "var/lib/dbus/machine-id"
    dbus.parent.mkdir(parents=True, exist_ok=True)
    dbus.symlink_to("/etc/machine-id")
    assert _verify(root2, options2).ok

    root3, options3, _ = _clean(tmp_path / "escape-id-case")
    dbus3 = root3 / "var/lib/dbus/machine-id"
    dbus3.parent.mkdir(parents=True, exist_ok=True)
    dbus3.symlink_to("/etc/passwd")
    _assert_failure(
        root3,
        options3,
        "symlink does not point to target /etc/machine-id",
    )


def test_verify_rejects_pacman_policy_relaxations_and_trustall(tmp_path):
    root, options, _runner = _clean(tmp_path)
    conf = root / "etc/pacman.conf"
    _replace(conf, "SigLevel = Required DatabaseOptional\n", "")
    _assert_failure(root, options, "has no active SigLevel = Required DatabaseOptional")

    root2, options2, _ = _clean(tmp_path / "unsafe-global-case")
    conf2 = root2 / "etc/pacman.conf"
    _replace(
        conf2,
        "SigLevel = Required DatabaseOptional\n",
        "SigLevel = Optional TrustAll\n",
    )
    _assert_failure(root2, options2, "unsafe global SigLevel")

    root3, options3, _ = _clean(tmp_path / "unsafe-repo-case")
    _append(
        root3 / "etc/pacman.conf",
        "\n[evil]\nSigLevel = Optional TrustAll\nServer = https://example.com\n",
    )
    _assert_failure(root3, options3, "relaxes or misconfigures SigLevel")

    root4, options4, _ = _clean(tmp_path / "no-lithos-case")
    _replace(
        root4 / "etc/pacman.conf",
        "[lithos]\nSigLevel = Required DatabaseOptional\n"
        "Include = /etc/pacman.d/lithos-mirrorlist\n",
        "",
    )
    _assert_failure(root4, options4, "missing the [lithos] repository")

    root5, options5, _ = _clean(tmp_path / "wrong-include-case")
    _replace(
        root5 / "etc/pacman.conf",
        "Include = /etc/pacman.d/lithos-mirrorlist",
        "Include = /etc/pacman.d/otherlist",
    )
    _assert_failure(root5, options5, "does not include /etc/pacman.d/lithos-mirrorlist")

    root6, options6, _ = _clean(tmp_path / "http-mirror-case")
    _replace(
        root6 / "etc/pacman.d/lithos-mirrorlist",
        "https://",
        "http://",
    )
    _assert_failure(root6, options6, "non-HTTPS Server entry")

    root7, options7, _ = _clean(tmp_path / "no-mirror-case")
    write_file(root7, "/etc/pacman.d/lithos-mirrorlist", "# no servers\n")
    _assert_failure(root7, options7, "has no active Server entry")

    root8, options8, _ = _clean(tmp_path / "trustall-case")
    write_file(root8, "/etc/pacman.d/custom.conf", "SigLevel = TrustAll\n")
    _assert_failure(root8, options8, "TrustAll directive/reference is forbidden")

    root9, options9, _ = _clean(tmp_path / "commented-siglevel-case")
    _replace(
        root9 / "etc/pacman.conf",
        "SigLevel = Required DatabaseOptional\n",
        "# SigLevel = Required DatabaseOptional\n",
    )
    _assert_failure(
        root9, options9, "has no active SigLevel = Required DatabaseOptional"
    )


def test_verify_rejects_invalid_fstab_entries(tmp_path):
    root, options, _runner = _clean(tmp_path)
    (root / "etc/fstab").unlink()
    _assert_failure(root, options, "missing target /etc/fstab")

    root2, options2, _ = _clean(tmp_path / "malformed-fstab-case")
    _append(root2 / "etc/fstab", "bad line\n")
    _assert_failure(root2, options2, "expected 6 fields")

    root3, options3, _ = _clean(tmp_path / "fstype-case")
    _append(root3 / "etc/fstab", "UUID=abc /data bogus defaults 0 0\n")
    _assert_failure(root3, options3, "unsupported fstype 'bogus'")

    root4, options4, _ = _clean(tmp_path / "duplicate-fstab-case")
    _append(root4 / "etc/fstab", "UUID=abc /home ext4 defaults 0 0\n")
    _assert_failure(root4, options4, "duplicate mount point /home")

    root5, options5, _ = _clean(tmp_path / "source-case")
    _append(root5 / "etc/fstab", "relative /data ext4 defaults 0 0\n")
    _assert_failure(root5, options5, "invalid source 'relative'")

    root6, options6, _ = _clean(tmp_path / "mountpoint-case")
    _append(root6 / "etc/fstab", "UUID=abc data ext4 defaults 0 0\n")
    _assert_failure(root6, options6, "invalid mount point 'data'")

    root7, options7, _ = _clean(tmp_path / "options-case")
    _append(root7 / "etc/fstab", "UUID=abc /data ext4 defaults,,noatime 0 0\n")
    _assert_failure(root7, options7, "invalid mount options")

    root8, options8, _ = _clean(tmp_path / "pass-case")
    _append(root8 / "etc/fstab", "UUID=abc /data ext4 defaults 9 9\n")
    _assert_failure(root8, options8, "invalid dump/pass values")


def test_verify_enforces_btrfs_and_layout_fstab_rules(tmp_path):
    root, options, _runner = _clean(tmp_path)
    fstab = root / "etc/fstab"
    lines = fstab.read_text(encoding="utf-8").splitlines()
    fstab.write_text(
        "\n".join(line for line in lines if "\t/home\t" not in line) + "\n",
        encoding="utf-8",
    )
    _assert_failure(root, options, "missing Btrfs subvolume entry for /home")

    root2, options2, _ = _clean(tmp_path / "compress-case")
    _replace(
        root2 / "etc/fstab",
        "subvol=@log,compress=zstd:3,noatime",
        "subvol=@log,noatime",
    )
    _assert_failure(root2, options2, "missing 'compress=zstd:3'")

    root3, options3, _ = _clean(tmp_path / "subvol-case")
    _replace(
        root3 / "etc/fstab",
        "subvol=@snapshots",
        "subvol=@wrong",
    )
    _assert_failure(root3, options3, "must use subvol=@snapshots")

    root4, options4, _ = _clean(tmp_path / "source-layout-case")
    _replace(
        root4 / "etc/fstab",
        f"{ROOT_SOURCE}\t/\tbtrfs",
        "UUID=wrong\t/\tbtrfs",
    )
    _assert_failure(root4, options4, "does not match selected")

    root5, options5, _ = _clean(tmp_path / "boot-entry-case")
    lines = (root5 / "etc/fstab").read_text(encoding="utf-8").splitlines()
    (root5 / "etc/fstab").write_text(
        "\n".join(line for line in lines if "\t/boot\t" not in line) + "\n",
        encoding="utf-8",
    )
    _assert_failure(root5, options5, "missing the /boot mount entry")

    root6, options6, _ = _clean(tmp_path / "boot-fstype-case")
    _replace(root6 / "etc/fstab", "\t/boot\tvfat\t", "\t/boot\text4\t")
    _assert_failure(root6, options6, "/boot must be vfat")


def test_verify_enforces_ext4_fstab_rules(tmp_path):
    root, options, _runner = _clean(
        tmp_path, layout=make_layout(filesystem=Filesystem.EXT4)
    )
    _replace(
        root / "etc/fstab",
        "\t/\text4\tdefaults,noatime",
        "\t/\text4\tsubvol=@,noatime",
    )
    _assert_failure(root, options, "unexpectedly contains subvol=")

    root2, options2, _ = _clean(
        tmp_path / "ext4-btrfs-entry-case",
        layout=make_layout(filesystem=Filesystem.EXT4),
    )
    _append(
        root2 / "etc/fstab",
        "UUID=44444444-4444-4444-4444-444444444444\t/data\tbtrfs\t"
        "subvol=@,compress=zstd:3,noatime\t0\t0\n",
    )
    _assert_failure(root2, options2, "unexpected btrfs entry")


def test_verify_rejects_invalid_crypttab_and_luks_layout(tmp_path):
    root, options, _runner = _clean(tmp_path)
    (root / "etc/crypttab").unlink()
    _assert_failure(root, options, "missing target /etc/crypttab")

    root2, options2, _ = _clean(tmp_path / "crypttab-short-case")
    _append(root2 / "etc/crypttab", "swap UUID=abc\n")
    _assert_failure(root2, options2, "expected 3 or 4 fields")

    root3, options3, _ = _clean(tmp_path / "crypttab-dup-case")
    _append(
        root3 / "etc/crypttab",
        "swap UUID=11111111-1111-1111-1111-111111111111 none luks\n"
        "swap UUID=22222222-2222-2222-2222-222222222222 none luks\n",
    )
    _assert_failure(root3, options3, "duplicate mapping 'swap'")

    root4, options4, _ = _clean(tmp_path / "crypttab-name-case")
    _append(root4 / "etc/crypttab", "bad/name UUID=abc none luks\n")
    _assert_failure(root4, options4, "invalid mapping name")

    root5, options5, _ = _clean(tmp_path / "crypttab-device-case")
    _append(root5 / "etc/crypttab", "swap not-a-device none luks\n")
    _assert_failure(root5, options5, "invalid device 'not-a-device'")

    root6, options6, _ = _clean(
        tmp_path / "crypttab-missing-entry-case",
        layout=make_layout(
            encrypted=True,
            crypttab_entries=(
                CrypttabEntry(
                    "cryptswap",
                    "UUID=55555555-5555-5555-5555-555555555555",
                ),
            ),
        ),
    )
    assert _verify(root6, options6).ok
    _replace(
        root6 / "etc/crypttab",
        "cryptswap",
        "# cryptswap",
    )
    _assert_failure(root6, options6, "missing expected mapping 'cryptswap'")

    root7, options7, _ = _clean(
        tmp_path / "cryptroot-uuid-case", layout=make_layout(encrypted=True)
    )
    _append(
        root7 / "etc/crypttab",
        "cryptroot UUID=99999999-9999-9999-9999-999999999999 none luks\n",
    )
    _assert_failure(root7, options7, "does not match LUKS2 UUID")
    assert LUKS_UUID != "99999999-9999-9999-9999-999999999999"


def test_verify_checks_systemd_boot_entries(tmp_path):
    root, options, _runner = _clean(tmp_path)
    (root / "boot/loader/loader.conf").unlink()
    _assert_failure(root, options, "missing /boot/loader/loader.conf")

    root2, options2, _ = _clean(tmp_path / "no-entries-dir-case")
    entries_dir = root2 / "boot/loader/entries"
    for entry in entries_dir.iterdir():
        entry.unlink()
    entries_dir.rmdir()
    _assert_failure(root2, options2, "missing /boot/loader/entries")

    root3, options3, _ = _clean(tmp_path / "no-entry-case")
    (root3 / "boot/loader/entries/lithos.conf").unlink()
    _assert_failure(root3, options3, "no systemd-boot loader entries found")

    root4, options4, _ = _clean(tmp_path / "missing-kernel-path-case")
    (root4 / "boot/vmlinuz-linux").unlink()
    _assert_failure(root4, options4, "path '/vmlinuz-linux' does not exist")

    root5, options5, _ = _clean(tmp_path / "missing-options-case")
    _replace(
        root5 / "boot/loader/entries/lithos.conf",
        "options ",
        "# options ",
    )
    _assert_failure(root5, options5, "missing options cmdline")

    root6, options6, _ = _clean(tmp_path / "missing-rootflags-case")
    _replace(
        root6 / "boot/loader/entries/lithos.conf",
        "rootflags=subvol=@,compress=zstd:3,noatime ",
        "",
    )
    _assert_failure(root6, options6, "missing required cmdline token")

    root7, options7, _ = _clean(tmp_path / "no-kernel-ref-case")
    _replace(
        root7 / "boot/loader/entries/lithos.conf",
        "linux /vmlinuz-linux",
        "# linux /vmlinuz-linux",
    )
    _assert_failure(root7, options7, "missing linux/efi kernel reference")


def test_verify_checks_encrypted_boot_cmdline(tmp_path):
    root, options, _runner = _clean(tmp_path, layout=make_layout(encrypted=True))
    entry = root / "boot/loader/entries/lithos.conf"
    _replace(
        entry,
        f"rd.luks.name={LUKS_UUID.lower()}=cryptroot ",
        "",
    )
    _assert_failure(root, options, "missing required cmdline token")


def test_verify_checks_grub_configuration(tmp_path):
    layout = make_layout(
        filesystem=Filesystem.EXT4,
        bootloader=Bootloader.GRUB,
        firmware=make_layout().firmware.__class__.BIOS,
    )
    root, options, _runner = _clean(tmp_path, layout=layout)
    _replace(
        root / "boot/grub/grub.cfg",
        "linux /vmlinuz-linux",
        "# linux /vmlinuz-linux",
    )
    _assert_failure(root, options, "has no active linux boot entry")

    root2, options2, _ = _clean(tmp_path / "grub-empty-case", layout=layout)
    (root2 / "boot/grub/grub.cfg").write_text("", encoding="utf-8")
    _assert_failure(root2, options2, "missing or empty /boot/grub/grub.cfg")

    root3, options3, _ = _clean(tmp_path / "grub-default-case", layout=layout)
    (root3 / "etc/default/grub").unlink()
    _assert_failure(root3, options3, "missing /etc/default/grub")

    root4, options4, _ = _clean(tmp_path / "grub-cmdline-case", layout=layout)
    default_grub = root4 / "etc/default/grub"
    lines = default_grub.read_text(encoding="utf-8").splitlines()
    default_grub.write_text(
        "\n".join(line for line in lines if not line.startswith("GRUB_CMDLINE")) + "\n",
        encoding="utf-8",
    )
    _assert_failure(root4, options4, "has no GRUB_CMDLINE_LINUX settings")


def test_verify_rejects_encrypted_grub_missing_luks_params(tmp_path):
    layout = make_layout(
        bootloader=Bootloader.GRUB,
        firmware=make_layout().firmware.__class__.UEFI,
        encrypted=True,
    )
    root, options, _runner = _clean(tmp_path, layout=layout)
    assert _verify(root, options).ok
    _replace(
        root / "boot/grub/grub.cfg",
        f"rd.luks.name={LUKS_UUID.lower()}=cryptroot ",
        "",
    )
    _assert_failure(root, options, "missing rd.luks.name=<UUID>=cryptroot")


def test_verify_rejects_broken_firewall_state(tmp_path):
    root, options, _runner = _clean(tmp_path)
    link = root / "etc/systemd/system/multi-user.target.wants/firewalld.service"
    link.unlink()
    _assert_failure(root, options, "missing firewalld.service enablement symlink")

    root2, options2, _ = _clean(tmp_path / "wrong-link-case")
    link2 = root2 / "etc/systemd/system/multi-user.target.wants/firewalld.service"
    link2.unlink()
    link2.symlink_to("/usr/lib/systemd/system/sddm.service")
    _assert_failure(root2, options2, "points to")

    root3, options3, _ = _clean(tmp_path / "missing-unit-case")
    (root3 / "usr/lib/systemd/system/firewalld.service").unlink()
    _assert_failure(root3, options3, "symlink target unit file is missing")

    root4, options4, _ = _clean(tmp_path / "missing-zone-case")
    (root4 / "etc/firewalld/zones/public.xml").unlink()
    _assert_failure(root4, options4, "missing target firewalld desktop zone")

    root5, options5, _ = _clean(tmp_path / "bad-zone-case")
    write_file(root5, "/etc/firewalld/zones/public.xml", "<zone>")
    _assert_failure(root5, options5, "invalid firewalld public zone XML")

    root6, options6, _ = _clean(tmp_path / "ssh-zone-case")
    write_file(
        root6,
        "/etc/firewalld/zones/public.xml",
        '<zone><service name="ssh"/></zone>',
    )
    _assert_failure(root6, options6, "exposes unexpected inbound service")

    root7, options7, _ = _clean(tmp_path / "ssh-missing-case", ssh_server=True)
    _replace(
        root7 / "etc/firewalld/zones/public.xml",
        '  <service name="ssh"/>\n',
        "",
    )
    _assert_failure(root7, options7, "does not allow ssh", ssh_server=True)

    root8, options8, _ = _clean(tmp_path / "no-firewalld-pkg-case")
    _remove_package(root8, "firewalld")
    _assert_failure(root8, options8, "firewalld is not installed")


def test_verify_rejects_remaining_live_runtime_state(tmp_path):
    root, options, _runner = _clean(tmp_path)
    write_file(
        root,
        "/etc/NetworkManager/system-connections/foo.nmconnection",
        "[connection]\n",
    )
    _assert_failure(root, options, "live NetworkManager connection profiles remain")

    root2, options2, _ = _clean(tmp_path / "nm-state-case")
    write_file(root2, "/var/lib/NetworkManager/state", "state\n")
    _assert_failure(root2, options2, "live NetworkManager runtime state")

    root3, options3, _ = _clean(tmp_path / "seed-case")
    write_file(root3, "/var/lib/systemd/random-seed", "seed\n")
    _assert_failure(root3, options3, "random-seed remains")

    root4, options4, _ = _clean(tmp_path / "history-case")
    write_file(root4, "/root/.bash_history", "ls\n")
    _assert_failure(root4, options4, "live shell history file remains")


def test_verify_checks_ssh_host_keys(tmp_path):
    root, options, _runner = _clean(tmp_path)
    write_file(root, "/etc/ssh/ssh_host_ed25519_key", "new-private\n", mode=0o600)
    write_file(root, "/etc/ssh/ssh_host_ed25519_key.pub", "ssh-ed25519 NEW\n")
    assert _verify(root, options).ok

    write_file(root, "/etc/ssh/ssh_host_ed25519_key.pub", LIVE_SSH_PUB + "\n")
    _assert_failure(root, options, "was copied from the live ISO")

    write_file(root, "/etc/ssh/ssh_host_ed25519_key.pub", "ssh-ed25519 NEW\n")
    (root / "etc/ssh/ssh_host_ed25519_key").chmod(0o644)
    _assert_failure(root, options, "permissions are too open")

    (root / "etc/ssh/ssh_host_ed25519_key").chmod(0o600)
    (root / "etc/ssh/ssh_host_ed25519_key.pub").unlink()
    _assert_failure(root, options, "missing its .pub pair")

    root2, options2, _ = _clean(tmp_path / "empty-key-case")
    write_file(root2, "/etc/ssh/ssh_host_ed25519_key", "", mode=0o600)
    write_file(root2, "/etc/ssh/ssh_host_ed25519_key.pub", "ssh-ed25519 NEW\n")
    _assert_failure(
        root2, options2, "SSH host key /etc/ssh/ssh_host_ed25519_key is empty"
    )


def test_verify_rejects_symlink_escapes_and_symlinked_config(tmp_path):
    root, options, _runner = _clean(tmp_path)
    outside = tmp_path / "outside-sudoers.d"
    outside.mkdir()
    sudoers_d = root / "etc/sudoers.d"
    for child in list(sudoers_d.iterdir()):
        child.unlink()
    sudoers_d.rmdir()
    sudoers_d.symlink_to(outside)
    report = _verify(root, options)
    assert not report.ok
    assert any("escapes target root" in item for item in report.failures), (
        report.format()
    )

    root2, options2, _ = _clean(tmp_path / "symlink-passwd-case")
    (root2 / "etc/passwd").unlink()
    outside_passwd = tmp_path / "outside-passwd"
    outside_passwd.write_text("root:x:0:0:root:/root:/bin/bash\n", encoding="utf-8")
    (root2 / "etc/passwd").symlink_to(outside_passwd)
    report2 = _verify(root2, options2)
    assert not report2.ok
    assert any("missing target /etc/passwd" in item for item in report2.failures)

    root3, options3, _ = _clean(tmp_path / "pacman-symlink-case")
    write_file(root3, "/etc/pacman.d/link.conf", "x\n")
    link = root3 / "etc/pacman.d/escape.conf"
    link.symlink_to(outside_passwd)
    _assert_failure(root3, options3, "symlink under /etc/pacman.d is forbidden")


def test_verify_rejects_corrupt_package_database(tmp_path):
    root, options, _runner = _clean(tmp_path)
    local = root / "var/lib/pacman/local"
    broken = local / "broken-1.0-1"
    broken.mkdir()
    (broken / "desc").write_text("%VERSION%\n1.0-1\n", encoding="utf-8")
    report = _verify(root, options)
    assert not report.ok
    assert any("lacks %NAME%" in item for item in report.failures), report.format()


def test_verify_layout_option_mismatch_detected(tmp_path):
    root, options, _runner = _clean(tmp_path)
    other_layout = make_layout(
        filesystem=Filesystem.EXT4,
        bootloader=Bootloader.SYSTEMD_BOOT,
    )
    _assert_failure(root, options, "does not match selected", layout=other_layout)


def test_verify_cli_exit_codes_and_output(tmp_path, capsys):
    root, options, _runner = _clean(tmp_path)
    argv = [
        "--target",
        str(root),
        "--live-machine-id",
        str(options.live_machine_id),
        "--live-root-hash",
        str(options.live_root_hash),
        "--filesystem",
        options.layout.filesystem.value,
        "--bootloader",
        options.layout.bootloader.value,
        "--firmware",
        options.layout.firmware.value,
        "--root-source",
        str(options.layout.root_source),
        "--boot-source",
        options.layout.boot_source,
        "--live-ssh-public-key",
        LIVE_SSH_PUB,
        "--username",
        "alice",
    ]
    assert verify_main(argv) == 0
    captured = capsys.readouterr()
    assert "all post-install checks passed" in captured.out

    (root / "etc/sudoers.d/lithos").write_text(
        "%wheel ALL=(ALL:ALL) NOPASSWD: ALL\n", encoding="utf-8"
    )
    assert verify_main(argv) == 1
    captured = capsys.readouterr()
    assert "active NOPASSWD rule is forbidden" in captured.err

    assert verify_main(["--target", "/"]) == 1
    captured = capsys.readouterr()
    assert "refusing to verify the live root filesystem" in captured.err


def test_verify_cli_rejects_incomplete_layout_options():
    with pytest.raises(SystemExit):
        verify_main(["--target", "/tmp/nonexistent", "--filesystem", "btrfs"])


def test_verify_cli_rejects_reserved_and_missing_selected_username(tmp_path, capsys):
    with pytest.raises(SystemExit) as exc:
        verify_main(["--target", str(tmp_path), "--username", "lithos"])
    assert exc.value.code == 2
    assert "reserved account name" in capsys.readouterr().err

    root, options, _runner = _clean(tmp_path / "selected-cli-case")
    argv = [
        "--target",
        str(root),
        "--live-machine-id",
        str(options.live_machine_id),
        "--live-root-hash",
        str(options.live_root_hash),
        "--filesystem",
        options.layout.filesystem.value,
        "--bootloader",
        options.layout.bootloader.value,
        "--firmware",
        options.layout.firmware.value,
        "--root-source",
        str(options.layout.root_source),
        "--boot-source",
        options.layout.boot_source,
        "--live-ssh-public-key",
        LIVE_SSH_PUB,
        "--username",
        "bob",
    ]
    assert verify_main(argv) == 1
    assert "selected login account 'bob' is missing" in capsys.readouterr().err
