# SPDX-License-Identifier: GPL-3.0-only
"""Offline tests for fail-closed cleanup and configuration in lithos_postinstall."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
from installer_test_support import (
    ALICE_HASH,
    LIVE_LITHOS_HASH,
    LIVE_MACHINE_ID,
    LIVE_ROOT_HASH,
    NEW_ROOT_HASH,
    FakeRunner,
    make_layout,
    make_live_target,
    make_options,
    make_verify_options,
    write_file,
)
from lithos_installer.cleanup import PostinstallOptions, apply_postinstall
from lithos_installer.errors import InstallerError, PostinstallError, TargetCommandError
from lithos_installer.layout import Bootloader, Filesystem, Firmware
from lithos_installer.verify import verify_target


def _clean(root: Path, **option_overrides):
    options = make_options(root, **option_overrides)
    make_live_target(root)
    runner = FakeRunner(root)
    apply_postinstall(options, runner)
    return options, runner


def test_cleanup_removes_live_artifacts_and_passes_verifier(tmp_path):
    root = tmp_path / "target"
    root.mkdir()
    options, runner = _clean(root)

    assert not (root / "etc/sudoers.d/lithos").exists()
    dropin = root / "etc/sudoers.d/10-lithos-wheel"
    assert dropin.read_text(encoding="utf-8") == "%wheel ALL=(ALL:ALL) ALL\n"
    assert oct(dropin.stat().st_mode & 0o777) == "0o440"
    assert not (root / "home/lithos").exists()
    passwd = (root / "etc/passwd").read_text(encoding="utf-8")
    assert "lithos" not in passwd
    assert "alice:x:1000:1000:Alice:/home/alice:/bin/bash" in passwd
    group = (root / "etc/group").read_text(encoding="utf-8")
    assert "lithos" not in group
    assert "wheel:x:10:alice" in group
    shadow = (root / "etc/shadow").read_text(encoding="utf-8")
    assert "\nlithos:" not in "\n" + shadow
    assert LIVE_LITHOS_HASH not in shadow
    assert "root:!:20000:0:99999:7:::" in shadow
    assert ALICE_HASH in shadow

    assert not (root / "etc/systemd/system/pacman-init.service").exists()
    assert not (root / "etc/systemd/system/etc-pacman.d-gnupg.mount").exists()
    assert not (
        root / "etc/systemd/system/multi-user.target.wants/pacman-init.service"
    ).exists()
    assert (
        root / "etc/systemd/system/multi-user.target.wants/sddm.service"
    ).is_symlink()
    assert (root / "etc/pacman.d/gnupg/pubring.gpg").is_file()
    assert (root / "etc/pacman.d/gnupg/trustdb.gpg").is_file()

    assert not (root / "usr/share/sddm/themes/lithos/theme.conf.user").exists()
    assert not (root / "etc/sddm.conf").exists()
    sddm_dropin = root / "etc/sddm.conf.d/10-lithos-theme.conf"
    assert sddm_dropin.read_text(encoding="utf-8") == "[Theme]\nCurrent=lithos\n"

    mkinitcpio = (root / "etc/mkinitcpio.conf").read_text(encoding="utf-8")
    assert "HOOKS=(" in mkinitcpio
    assert "systemd" in mkinitcpio
    assert "archiso" not in mkinitcpio
    assert "udev" not in mkinitcpio
    assert "sd-encrypt" not in mkinitcpio
    assert not (root / "etc/mkinitcpio.conf.d/archiso.conf").exists()
    assert not (root / "etc/mkinitcpio.d/archiso.preset").exists()
    assert (root / "etc/mkinitcpio.d/linux.preset").is_file()
    assert not any(
        "mkinitcpio-archiso" in (entry / "desc").read_text(encoding="utf-8")
        for entry in (root / "var/lib/pacman/local").iterdir()
        if entry.is_dir()
    )
    assert (root / "boot/initramfs-linux.img").stat().st_size > 0
    assert (
        (root / "boot/loader/loader.conf")
        .read_text(encoding="utf-8")
        .startswith("default lithos.conf\n")
    )
    entry = (root / "boot/loader/entries/lithos.conf").read_text(encoding="utf-8")
    assert "linux /vmlinuz-linux" in entry
    assert "initrd /initramfs-linux.img" in entry
    assert "rootflags=subvol=@,compress=zstd:3,noatime" in entry
    assert (root / "boot/EFI/systemd/systemd-bootx64.efi").is_file()

    machine_id = (root / "etc/machine-id").read_text(encoding="utf-8")
    assert machine_id.endswith("\n")
    body = machine_id.removesuffix("\n")
    assert len(body) == 32
    assert body != LIVE_MACHINE_ID
    assert body != "0" * 32
    assert oct((root / "etc/machine-id").stat().st_mode & 0o777) == "0o444"
    assert not (root / "var/lib/dbus/machine-id").exists()
    assert not (root / "var/lib/systemd/random-seed").exists()

    pacman_conf = (root / "etc/pacman.conf").read_text(encoding="utf-8")
    assert "SigLevel = Required DatabaseOptional" in pacman_conf
    assert "[lithos]" in pacman_conf
    assert "TrustAll" not in pacman_conf
    assert not (root / "etc/pacman.d/hooks/uncomment-mirrors.hook").exists()

    assert not (
        root / "etc/NetworkManager/system-connections/live.nmconnection"
    ).exists()
    assert list((root / "var/lib/NetworkManager").iterdir()) == []
    assert not (root / "root/.bash_history").exists()
    assert not (root / "root/.zsh_history").exists()
    assert not (root / "root/.python_history").exists()
    assert not (root / "root/.lesshst").exists()
    assert list((root / "etc/ssh").glob("ssh_host_*")) == []
    assert (root / "etc/ssh").is_dir()

    fstab = (root / "etc/fstab").read_text(encoding="utf-8")
    assert "subvol=@,compress=zstd:3,noatime" in fstab
    assert "/etc/pacman.d/gnupg" not in fstab
    assert (root / "etc/firewalld/zones/public.xml").is_file()
    assert os.path.islink(
        root / "etc/systemd/system/multi-user.target.wants/firewalld.service"
    )
    assert (root / "etc/localtime").is_symlink()
    assert os.readlink(root / "etc/localtime") == "/usr/share/zoneinfo/UTC"

    assert runner.commands == [
        ["pacman", "-Rns", "--noconfirm", "mkinitcpio-archiso"],
        ["pacman-key", "--init"],
        ["pacman-key", "--populate", "archlinux", "lithos"],
        ["systemctl", "enable", "firewalld.service"],
        ["bootctl", "install", "--esp-path=/boot"],
        ["mkinitcpio", "-P"],
    ]
    assert verify_target(make_verify_options(options)).ok


def test_cleanup_accepts_selected_username_and_verifier_checks_it(tmp_path):
    root = tmp_path / "target"
    root.mkdir()
    options, _runner = _clean(root, username="alice")

    passwd = (root / "etc/passwd").read_text(encoding="utf-8")
    assert "alice:x:1000:1000:Alice:/home/alice:/bin/bash" in passwd
    assert "lithos" not in passwd
    report = verify_target(make_verify_options(options))
    assert report.ok, report.format()


def test_cleanup_fails_closed_when_selected_username_is_missing(tmp_path):
    root = tmp_path / "target"
    root.mkdir()
    with pytest.raises(
        PostinstallError, match="selected login account 'bob' is missing"
    ):
        _clean(root, username="bob")


def test_grub_ext4_bios_cleanup_regenerates_config(tmp_path):
    root = tmp_path / "target"
    root.mkdir()
    layout = make_layout(
        filesystem=Filesystem.EXT4,
        bootloader=Bootloader.GRUB,
        firmware=Firmware.BIOS,
    )
    options, runner = _clean(root, layout=layout)

    assert ["grub-mkconfig", "-o", "/boot/grub/grub.cfg"] in runner.commands
    assert ["bootctl", "install", "--esp-path=/boot"] not in runner.commands
    grub_cfg = (root / "boot/grub/grub.cfg").read_text(encoding="utf-8")
    assert "linux /vmlinuz-linux" in grub_cfg
    assert "rootflags=" not in grub_cfg
    fstab = (root / "etc/fstab").read_text(encoding="utf-8")
    assert "\t/\text4\tdefaults,noatime\t0\t1" in fstab
    assert "\t/boot\text4\tdefaults,noatime\t0\t2" in fstab
    assert "subvol=" not in fstab
    default_grub = (root / "etc/default/grub").read_text(encoding="utf-8")
    assert "GRUB_CMDLINE_LINUX=" in default_grub
    assert f"root={options.layout.root_source}" in default_grub
    assert verify_target(make_verify_options(options)).ok


def test_encrypted_btrfs_layout_cleanup_and_verify(tmp_path):
    root = tmp_path / "target"
    root.mkdir()
    layout = make_layout(encrypted=True)
    options, _runner = _clean(root, layout=layout)

    mkinitcpio = (root / "etc/mkinitcpio.conf").read_text(encoding="utf-8")
    assert "systemd" in mkinitcpio
    assert "sd-encrypt" in mkinitcpio
    assert "udev" not in mkinitcpio
    entry = (root / "boot/loader/entries/lithos.conf").read_text(encoding="utf-8")
    assert f"rd.luks.name={layout.luks_uuid}=cryptroot" in entry
    assert "root=/dev/mapper/cryptroot" in entry
    fstab = (root / "etc/fstab").read_text(encoding="utf-8")
    assert "/dev/mapper/cryptroot" in fstab
    assert verify_target(make_verify_options(options)).ok


def test_ssh_server_option_updates_zone_and_verifier(tmp_path):
    root = tmp_path / "target"
    root.mkdir()
    options, _runner = _clean(root, ssh_server=True)
    zone = (root / "etc/firewalld/zones/public.xml").read_text(encoding="utf-8")
    assert 'name="ssh"' in zone
    assert verify_target(make_verify_options(options, ssh_server=True)).ok
    report = verify_target(make_verify_options(options, ssh_server=False))
    assert not report.ok
    assert any("exposes unexpected inbound service" in item for item in report.failures)


def test_root_password_hash_option_is_written_and_verified(tmp_path):
    root = tmp_path / "target"
    root.mkdir()
    options, _runner = _clean(root, root_password_hash=NEW_ROOT_HASH)
    shadow = (root / "etc/shadow").read_text(encoding="utf-8")
    assert f"root:{NEW_ROOT_HASH}:" in shadow
    assert LIVE_ROOT_HASH not in shadow
    assert verify_target(make_verify_options(options)).ok


def test_cleanup_rejects_live_root_hash_as_new_password(tmp_path):
    root = tmp_path / "target"
    root.mkdir()
    with pytest.raises(InstallerError, match="live ISO root password hash"):
        make_options(root, root_password_hash=LIVE_ROOT_HASH)


def test_cleanup_rejects_target_equal_to_live_root():
    with pytest.raises(PostinstallError, match="live root filesystem"):
        apply_postinstall(make_options(Path("/")))


def test_cleanup_rejects_relative_or_missing_target(tmp_path):
    layout = make_layout()
    relative = PostinstallOptions(
        target_root=Path("relative-target"),
        layout=layout,
    )
    with pytest.raises(PostinstallError, match="absolute path"):
        apply_postinstall(relative)
    missing = make_options(tmp_path / "does-not-exist")
    with pytest.raises(PostinstallError, match="missing or not a directory"):
        apply_postinstall(missing)


def test_cleanup_fails_closed_when_target_command_fails(tmp_path):
    root = tmp_path / "target"
    root.mkdir()
    options = make_options(root)
    make_live_target(root)
    runner = FakeRunner(root)
    runner.fail_on = "pacman"
    with pytest.raises(TargetCommandError, match="injected target command failure"):
        apply_postinstall(options, runner)
    # The forbidden archiso package must still be detected by the verifier.
    report = verify_target(make_verify_options(options))
    assert not report.ok
    assert any("mkinitcpio-archiso" in item for item in report.failures)


def test_cleanup_fails_closed_if_target_install_verify_fails(tmp_path):
    root = tmp_path / "target"
    root.mkdir()
    options = make_options(root)
    make_live_target(root)

    class BrokenRunner(FakeRunner):
        def run(self, args, *, check=True):
            if args[0] == "pacman":
                self.commands.append(list(args))
                return subprocess.CompletedProcess(list(args), 0, "", "")
            return super().run(args, check=check)

    with pytest.raises(PostinstallError, match="mkinitcpio-archiso"):
        apply_postinstall(options, BrokenRunner(root))


def test_cleanup_refuses_archiso_reference_in_normal_preset(tmp_path):
    root = tmp_path / "target"
    root.mkdir()
    options = make_options(root)
    make_live_target(root)
    write_file(
        root,
        "/etc/mkinitcpio.d/linux.preset",
        'ALL_config="/etc/mkinitcpio.conf"\nHOOKS=(archiso)\n',
    )
    with pytest.raises(PostinstallError, match="archiso reference"):
        apply_postinstall(options, FakeRunner(root))


def test_cleanup_rejects_symlinked_parent_escape(tmp_path):
    root = tmp_path / "target"
    root.mkdir()
    options = make_options(root)
    make_live_target(root)
    outside = tmp_path / "outside"
    outside.mkdir()
    (root / "etc/firewalld").symlink_to(outside)
    with pytest.raises(PostinstallError, match="escapes target root"):
        apply_postinstall(options, FakeRunner(root))


def test_cleanup_rejects_symlinked_mkinitcpio_dropin_dir(tmp_path):
    root = tmp_path / "target"
    root.mkdir()
    options = make_options(root)
    make_live_target(root)
    other = root / "opt/other"
    other.mkdir(parents=True)
    dropin_dir = root / "etc/mkinitcpio.conf.d"
    for child in list(dropin_dir.iterdir()):
        child.unlink()
    dropin_dir.rmdir()
    dropin_dir.symlink_to(other)
    with pytest.raises(PostinstallError, match="symlinked target directory"):
        apply_postinstall(options, FakeRunner(root))


def test_cleanup_rejects_symlinked_accounts_file(tmp_path):
    root = tmp_path / "target"
    root.mkdir()
    options = make_options(root)
    make_live_target(root)
    outside = tmp_path / "outside-passwd"
    outside.write_text("root:x:0:0:root:/root:/bin/bash\n", encoding="utf-8")
    (root / "etc/passwd").unlink()
    (root / "etc/passwd").symlink_to(outside)
    with pytest.raises(PostinstallError, match="missing or not a regular file"):
        apply_postinstall(options, FakeRunner(root))
