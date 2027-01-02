# SPDX-License-Identifier: GPL-3.0-only
"""Offline test fixtures for the Phase 2A installer core and wrappers."""

from __future__ import annotations

import os
import subprocess
from collections.abc import Sequence
from pathlib import Path

from lithos_installer.cleanup import PostinstallOptions, apply_postinstall
from lithos_installer.errors import TargetCommandError
from lithos_installer.layout import (
    Bootloader,
    CrypttabEntry,
    Filesystem,
    Firmware,
    StorageLayout,
)
from lithos_installer.verify import VerifyOptions

LIVE_MACHINE_ID = "11111111111111111111111111111111"
LIVE_ROOT_HASH = "$6$live$LIVEHASH"
LIVE_LITHOS_HASH = "$6$live$LITHOSHASH"
NEW_ROOT_HASH = "$6$new$NEWHASH"
ALICE_HASH = "$6$user$ALICEHASH"
LIVE_SSH_PUB = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAILiveKey test@lithos"
ROOT_SOURCE = "UUID=22222222-2222-2222-2222-222222222222"
BOOT_SOURCE = "UUID=33333333-3333-3333-3333-333333333333"
LUKS_UUID = "44444444-4444-4444-4444-444444444444"


def make_layout(
    *,
    filesystem: Filesystem = Filesystem.BTRFS,
    bootloader: Bootloader = Bootloader.SYSTEMD_BOOT,
    firmware: Firmware = Firmware.UEFI,
    encrypted: bool = False,
    luks_uuid: str | None = None,
    crypttab_entries: tuple[CrypttabEntry, ...] = (),
) -> StorageLayout:
    return StorageLayout(
        filesystem=filesystem,
        bootloader=bootloader,
        firmware=firmware,
        boot_source=BOOT_SOURCE,
        root_source=None if encrypted else ROOT_SOURCE,
        encrypted=encrypted,
        luks_uuid=luks_uuid or (LUKS_UUID if encrypted else None),
        crypttab_entries=crypttab_entries,
    )


def make_options(
    root: Path,
    *,
    layout: StorageLayout | None = None,
    **overrides: object,
) -> PostinstallOptions:
    values: dict[str, object] = {
        "target_root": root,
        "layout": layout or make_layout(),
        "live_machine_id": LIVE_MACHINE_ID,
        "live_root_hash": LIVE_ROOT_HASH,
        "live_ssh_public_keys": (LIVE_SSH_PUB,),
    }
    values.update(overrides)
    return PostinstallOptions(**values)  # type: ignore[arg-type]


def make_verify_options(
    options: PostinstallOptions, **overrides: object
) -> VerifyOptions:
    values: dict[str, object] = {
        "target_root": options.target_root,
        "live_machine_id": options.live_machine_id,
        "live_root_hash": options.live_root_hash,
        "layout": options.layout,
        "username": options.username,
        "ssh_server": options.ssh_server,
        "live_ssh_public_keys": options.live_ssh_public_keys,
    }
    values.update(overrides)
    return VerifyOptions(**values)  # type: ignore[arg-type]


def write_file(root: Path, relative: str, content: str, *, mode: int = 0o644) -> Path:
    path = root / relative.lstrip("/")
    path.parent.mkdir(parents=True, exist_ok=True)
    if os.path.lexists(path):
        path.unlink()
    path.write_text(content, encoding="utf-8")
    path.chmod(mode)
    return path


def write_bytes(
    root: Path, relative: str, content: bytes, *, mode: int = 0o644
) -> Path:
    path = root / relative.lstrip("/")
    path.parent.mkdir(parents=True, exist_ok=True)
    if os.path.lexists(path):
        path.unlink()
    path.write_bytes(content)
    path.chmod(mode)
    return path


def make_symlink(root: Path, relative: str, target: str) -> Path:
    path = root / relative.lstrip("/")
    path.parent.mkdir(parents=True, exist_ok=True)
    if os.path.lexists(path):
        path.unlink()
    path.symlink_to(target)
    return path


def _add_pacman_package(
    root: Path, dirname: str, name: str, files: Sequence[str] = ()
) -> None:
    base = f"var/lib/pacman/local/{dirname}"
    write_file(root, f"{base}/desc", f"%NAME%\n{name}\n\n%VERSION%\n1.0-1\n")
    file_body = "%FILES%\n" + "".join(f"{entry}\n" for entry in files)
    write_file(root, f"{base}/files", file_body)


def make_live_target(root: Path) -> None:
    """Create a synthetic mounted target mirroring the live ISO overlay."""

    write_file(
        root,
        "/etc/passwd",
        "root:x:0:0:root:/root:/bin/bash\n"
        "daemon:x:2:2:daemon:/sbin:/usr/sbin/nologin\n"
        "alice:x:1000:1000:Alice:/home/alice:/bin/bash\n"
        "lithos:x:1000:1000:Lithos Live:/home/lithos:/bin/bash\n",
    )
    write_file(
        root,
        "/etc/shadow",
        f"root:{LIVE_ROOT_HASH}:20000:0:99999:7:::\n"
        "daemon:!:20000:0:99999:7:::\n"
        f"alice:{ALICE_HASH}:20000:0:99999:7:::\n"
        f"lithos:{LIVE_LITHOS_HASH}:20000:0:99999:7:::\n",
        mode=0o600,
    )
    write_file(
        root,
        "/etc/group",
        "root:x:0:\nwheel:x:10:alice,lithos\nalice:x:1000:\nlithos:x:1000:\n",
    )
    write_file(
        root,
        "/etc/gshadow",
        "root:!::\nwheel:!::alice,lithos\nalice:!::\nlithos:!::\n",
        mode=0o600,
    )
    (root / "home/lithos").mkdir(parents=True)
    write_file(root, "/home/lithos/.bashrc", "# live\n")
    (root / "home/alice").mkdir(parents=True)

    write_file(
        root,
        "/etc/sudoers",
        "root ALL=(ALL:ALL) ALL\n@includedir /etc/sudoers.d\n",
        mode=0o440,
    )
    write_file(
        root,
        "/etc/sudoers.d/lithos",
        "%wheel ALL=(ALL:ALL) NOPASSWD: ALL\n",
        mode=0o440,
    )

    write_file(root, "/etc/systemd/system/pacman-init.service", "[Unit]\n")
    write_file(
        root,
        "/etc/systemd/system/etc-pacman.d-gnupg.mount",
        "[Mount]\nWhere=/etc/pacman.d/gnupg\n",
    )
    write_file(
        root,
        "/usr/lib/systemd/system/firewalld.service",
        "[Unit]\nDescription=firewalld\n",
    )
    write_file(
        root,
        "/usr/lib/systemd/system/sddm.service",
        "[Unit]\nDescription=SDDM\n",
    )
    make_symlink(
        root,
        "/etc/systemd/system/multi-user.target.wants/pacman-init.service",
        "/etc/systemd/system/pacman-init.service",
    )
    make_symlink(
        root,
        "/etc/systemd/system/multi-user.target.wants/sddm.service",
        "/usr/lib/systemd/system/sddm.service",
    )

    write_file(
        root,
        "/usr/share/sddm/themes/lithos/theme.conf",
        "[General]\nbackground=background.png\nshowLiveHint=false\n",
    )
    write_file(
        root,
        "/usr/share/sddm/themes/lithos/theme.conf.user",
        "[General]\nshowLiveHint=true\nsubtitle=LIVE\n",
    )
    write_file(root, "/etc/sddm.conf", "[Theme]\nCurrent=breeze\n")

    write_file(
        root,
        "/etc/mkinitcpio.conf",
        "MODULES=()\n"
        "HOOKS=(base udev plymouth microcode modconf kms memdisk archiso "
        "archiso_loop_mnt block filesystems keyboard)\n",
    )
    write_file(
        root,
        "/etc/mkinitcpio.conf.d/archiso.conf",
        "HOOKS=(base udev plymouth microcode modconf kms memdisk archiso "
        "archiso_loop_mnt block filesystems keyboard)\n",
    )
    write_file(
        root,
        "/etc/mkinitcpio.d/archiso.preset",
        'PRESETS=("archiso")\nALL_config="/etc/mkinitcpio.conf"\n',
    )
    write_file(
        root,
        "/etc/mkinitcpio.d/linux.preset",
        'PRESETS=("default")\nALL_config="/etc/mkinitcpio.conf"\n'
        'default_image="/boot/initramfs-linux.img"\n',
    )

    write_file(root, "/etc/pacman.conf", "[options]\nSigLevel = Never\n")
    write_file(
        root,
        "/etc/pacman.d/lithos-mirrorlist",
        "Server = https://github.com/uttampaliwal/lithos/releases/download/"
        "repo-x86_64\n",
    )
    write_file(
        root,
        "/etc/pacman.d/mirrorlist",
        "Server = https://geo.mirror.pkgbuild.com/$repo/os/$arch\n",
    )
    write_file(root, "/etc/pacman.d/hooks/uncomment-mirrors.hook", "[Trigger]\n")
    write_file(root, "/etc/pacman.d/gnupg/old-state", "live keyring\n")

    write_file(
        root,
        "/etc/NetworkManager/system-connections/live.nmconnection",
        "[connection]\nid=live\n",
    )
    write_file(
        root,
        "/var/lib/NetworkManager/NetworkManager.state",
        "[main]\nNetworkingEnabled=true\n",
    )
    write_file(root, "/root/.bash_history", "ls /etc\n")
    write_file(root, "/root/.zsh_history", "ls /etc\n")
    write_file(root, "/root/.python_history", "print(1)\n")
    write_file(root, "/root/.lesshst", "less\n")
    write_bytes(root, "/var/lib/systemd/random-seed", b"seed-bytes\n")

    write_file(
        root,
        "/etc/ssh/ssh_host_ed25519_key",
        "LIVE PRIVATE KEY\n",
        mode=0o600,
    )
    write_file(
        root,
        "/etc/ssh/ssh_host_ed25519_key.pub",
        LIVE_SSH_PUB + "\n",
        mode=0o644,
    )

    write_file(
        root,
        "/etc/machine-id",
        LIVE_MACHINE_ID + "\n",
        mode=0o444,
    )
    write_file(
        root,
        "/var/lib/dbus/machine-id",
        LIVE_MACHINE_ID + "\n",
        mode=0o444,
    )
    write_file(
        root,
        "/etc/fstab",
        "tmpfs /etc/pacman.d/gnupg tmpfs mode=0755 0 0\n",
    )
    write_file(root, "/etc/crypttab", "# live crypttab\n")
    write_file(root, "/etc/localtime", "placeholder\n")

    write_bytes(root, "/boot/vmlinuz-linux", b"kernel-image")
    (root / "boot/grub").mkdir(parents=True, exist_ok=True)
    write_file(
        root,
        "/etc/default/grub",
        'GRUB_CMDLINE_LINUX_DEFAULT="quiet splash"\n',
    )

    _add_pacman_package(
        root,
        "linux-6.12.1-1",
        "linux",
        (
            "usr/",
            "usr/lib/",
            "usr/lib/modules/",
            "usr/lib/modules/6.12.1-1/",
            "usr/lib/modules/6.12.1-1/vmlinuz",
        ),
    )
    _add_pacman_package(
        root, "firewalld-2.3-1", "firewalld", ("usr/", "usr/bin/firewall-cmd")
    )
    _add_pacman_package(
        root,
        "mkinitcpio-archiso-71-1",
        "mkinitcpio-archiso",
        ("usr/", "usr/lib/initcpio/install/archiso"),
    )


class FakeRunner:
    """Offline CommandRunner simulating target chroot commands on a temp root."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.commands: list[list[str]] = []
        self.fail_on: str | None = None

    def _fail(
        self, args: Sequence[str], check: bool
    ) -> subprocess.CompletedProcess[str]:
        if check:
            raise TargetCommandError(
                f"injected target command failure: {' '.join(args)}", returncode=1
            )
        return subprocess.CompletedProcess(list(args), 1, "", "injected failure")

    def run(
        self, args: Sequence[str], *, check: bool = True
    ) -> subprocess.CompletedProcess[str]:
        command = [str(arg) for arg in args]
        self.commands.append(command)
        if self.fail_on is not None and command and command[0] == self.fail_on:
            return self._fail(command, check)

        program = command[0]
        if program == "pacman-key":
            gnupg = self.root / "etc/pacman.d/gnupg"
            gnupg.mkdir(parents=True, exist_ok=True)
            if command[1:] == ["--init"]:
                (gnupg / "pubring.gpg").write_bytes(b"fake-pubring")
            elif command[1:] == ["--populate", "archlinux", "lithos"]:
                (gnupg / "trustdb.gpg").write_bytes(b"fake-trustdb")
            else:
                raise AssertionError(f"unexpected pacman-key command: {command}")
        elif program == "pacman":
            if command[1:] != ["-Rns", "--noconfirm", "mkinitcpio-archiso"]:
                raise AssertionError(f"unexpected pacman command: {command}")
            local = self.root / "var/lib/pacman/local"
            removed = False
            for entry in sorted(local.iterdir()):
                desc = entry / "desc"
                if not desc.is_file():
                    continue
                if "%NAME%\nmkinitcpio-archiso" in desc.read_text(encoding="utf-8"):
                    for child in sorted(entry.rglob("*"), reverse=True):
                        if child.is_file() or child.is_symlink():
                            child.unlink()
                        elif child.is_dir():
                            child.rmdir()
                    entry.rmdir()
                    removed = True
            if not removed:
                if check:
                    raise TargetCommandError(
                        "mkinitcpio-archiso is not installed", returncode=1
                    )
                return subprocess.CompletedProcess(command, 1, "", "not installed")
        elif program == "systemctl":
            if command[1:] != ["enable", "firewalld.service"]:
                raise AssertionError(f"unexpected systemctl command: {command}")
            wants = self.root / "etc/systemd/system/multi-user.target.wants"
            wants.mkdir(parents=True, exist_ok=True)
            link = wants / "firewalld.service"
            if os.path.lexists(link):
                link.unlink()
            link.symlink_to("/usr/lib/systemd/system/firewalld.service")
        elif program == "bootctl":
            if command[1:] != ["install", "--esp-path=/boot"]:
                raise AssertionError(f"unexpected bootctl command: {command}")
            write_bytes(
                self.root, "/boot/EFI/systemd/systemd-bootx64.efi", b"fake-boot"
            )
        elif program == "mkinitcpio":
            if command[1:] != ["-P"]:
                raise AssertionError(f"unexpected mkinitcpio command: {command}")
            kernels = _kernel_packages(self.root) or ["linux"]
            for kernel in kernels:
                write_bytes(
                    self.root,
                    f"/boot/initramfs-{kernel}.img",
                    b"fake-initramfs",
                )
        elif program == "grub-mkconfig":
            if command[1:] != ["-o", "/boot/grub/grub.cfg"]:
                raise AssertionError(f"unexpected grub-mkconfig command: {command}")
            cmdline = _grub_cmdline(self.root)
            write_file(
                self.root,
                "/boot/grub/grub.cfg",
                "set default=0\n"
                "menuentry 'Lithos Linux' {\n"
                f"    linux /vmlinuz-linux {cmdline}\n"
                "    initrd /initramfs-linux.img\n"
                "}\n",
            )
        else:
            raise AssertionError(f"unexpected target command: {command}")
        return subprocess.CompletedProcess(command, 0, "", "")


def _kernel_packages(root: Path) -> list[str]:
    local = root / "var/lib/pacman/local"
    kernels: list[str] = []
    if not local.is_dir():
        return kernels
    for entry in sorted(local.iterdir()):
        desc = entry / "desc"
        files = entry / "files"
        if not desc.is_file() or not files.is_file():
            continue
        desc_text = desc.read_text(encoding="utf-8")
        if "%NAME%" not in desc_text:
            continue
        name = desc_text.split("%NAME%\n", 1)[1].splitlines()[0]
        if "usr/lib/modules/" in files.read_text(
            encoding="utf-8"
        ) and "vmlinuz" in files.read_text(encoding="utf-8"):
            kernels.append(name)
    return sorted(kernels)


def _grub_cmdline(root: Path) -> str:
    parts: list[str] = []
    path = root / "etc/default/grub"
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key, value = stripped.split("=", 1)
            if key in {"GRUB_CMDLINE_LINUX", "GRUB_CMDLINE_LINUX_DEFAULT"}:
                value = value.strip()
                if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                    value = value[1:-1]
                parts.append(value)
    return " ".join(parts)


def apply_clean_install(
    root: Path,
    *,
    layout: StorageLayout | None = None,
    runner: FakeRunner | None = None,
    **option_overrides: object,
) -> tuple[PostinstallOptions, FakeRunner]:
    options = make_options(root, layout=layout, **option_overrides)
    make_live_target(root)
    target_runner = runner or FakeRunner(root)
    apply_postinstall(options, target_runner)
    return options, target_runner


def make_clean_target(
    tmp_path: Path,
    *,
    layout: StorageLayout | None = None,
    **option_overrides: object,
) -> tuple[Path, PostinstallOptions, FakeRunner]:
    root = tmp_path / "target"
    root.mkdir(parents=True)
    options, runner = apply_clean_install(root, layout=layout, **option_overrides)
    return root, options, runner
