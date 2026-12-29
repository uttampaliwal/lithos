#!/usr/bin/env bash
# Lithos headless QEMU smoke test.
#
# Boots the ISO in BIOS (default) or UEFI mode with a serial console, logs in
# as the live user, and checks basic system and service health.
#
# The ISO must have been built with console=ttyS0 in its kernel parameters:
#   make build KERNEL_PARAMS="quiet splash cow_spacesize=50% console=ttyS0"
#
# Usage:
#   scripts/qemu-smoke.sh [bios|efi] [ISO]
#
# Environment:
#   SMOKE_TIMEOUT=240          Total QEMU timeout in seconds
#   SMOKE_SCREENDUMP_DIR=      Optional directory for PPM screenshot (sddm.ppm)
#   SMOKE_LOG=                 Optional path to save the serial transcript
#   QEMU_MEM=2048              Guest RAM in MiB
#   OVMF_CODE / OVMF_VARS      UEFI firmware paths (4 MiB images)

set -euo pipefail

usage() {
    cat <<'EOF'
Usage: scripts/qemu-smoke.sh [bios|efi] [ISO]

Headless QEMU boot smoke test over the serial console. The ISO must include
console=ttyS0 in its boot configuration (pass KERNEL_PARAMS at build time).

Environment:
  SMOKE_TIMEOUT=240       Total QEMU timeout in seconds
  SMOKE_SCREENDUMP_DIR=   Save a PPM screenshot of SDDM once sddm.service is active
  SMOKE_LOG=              Save the serial transcript to this file
  QEMU_MEM=2048           Guest memory in MiB
  OVMF_CODE, OVMF_VARS    UEFI firmware paths (4 MiB images)
EOF
}

if [[ ${1:-} == "-h" || ${1:-} == "--help" ]]; then
    usage
    exit 0
fi
if (( $# > 2 )); then
    usage >&2
    exit 2
fi

MODE="${1:-bios}"
ISO="${2:-}"
if [[ "$MODE" != "bios" && "$MODE" != "efi" ]]; then
    echo "error: mode must be 'bios' or 'efi' (got '$MODE')" >&2
    usage >&2
    exit 2
fi

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd)"

if [[ -z "$ISO" ]]; then
    shopt -s nullglob
    isos=("$REPO_ROOT"/out/*.iso)
    if (( ${#isos[@]} == 0 )); then
        echo "error: no ISO found in $REPO_ROOT/out; build one or pass an ISO path" >&2
        exit 1
    fi
    ISO="${isos[0]}"
    echo "Using ISO: $ISO"
fi

if [[ ! -f "$ISO" ]]; then
    echo "error: ISO not found: $ISO" >&2
    exit 1
fi
ISO="$(cd -- "$(dirname -- "$ISO")" && pwd)/$(basename -- "$ISO")"

missing_tools=()
for tool in qemu-system-x86_64 python3 xorriso timeout; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        missing_tools+=("$tool")
    fi
done
if (( ${#missing_tools[@]} > 0 )); then
    echo "error: missing required tools: ${missing_tools[*]}" >&2
    exit 1
fi

if [[ "$MODE" == "efi" ]]; then
    OVMF_CODE="${OVMF_CODE:-/usr/share/edk2/x64/OVMF_CODE.4m.fd}"
    OVMF_VARS="${OVMF_VARS:-/usr/share/edk2/x64/OVMF_VARS.4m.fd}"
    if [[ ! -r "$OVMF_CODE" || ! -r "$OVMF_VARS" ]]; then
        echo "error: OVMF firmware not readable: $OVMF_CODE / $OVMF_VARS" >&2
        exit 1
    fi
fi

SMOKE_TMP="$(mktemp -d "${TMPDIR:-/tmp}/lithos-smoke.XXXXXX")"
cleanup() {
    rm -rf -- "$SMOKE_TMP"
}
trap cleanup EXIT

case "$MODE" in
    bios) CFG_PATH="/boot/syslinux/syslinux.cfg" ;;
    efi)  CFG_PATH="/boot/grub/grub.cfg" ;;
esac

if ! xorriso -osirrox on -indev "$ISO" -extract "$CFG_PATH" "$SMOKE_TMP/boot.cfg" >/dev/null 2>&1; then
    echo "error: could not read $CFG_PATH from $ISO" >&2
    exit 1
fi
if ! grep -qF 'console=ttyS0' "$SMOKE_TMP/boot.cfg"; then
    echo "error: $ISO was built without console=ttyS0 in $CFG_PATH." >&2
    echo "Rebuild it with a serial-enabled kernel command line:" >&2
    echo "  make build KERNEL_PARAMS=\"quiet splash cow_spacesize=50% console=ttyS0\"" >&2
    exit 1
fi

if [[ -n "${SMOKE_SCREENDUMP_DIR:-}" ]]; then
    mkdir -p "$SMOKE_SCREENDUMP_DIR"
    SMOKE_SCREENDUMP_DIR="$(cd -- "$SMOKE_SCREENDUMP_DIR" && pwd)"
fi

if [[ -n "${SMOKE_LOG:-}" ]]; then
    SMOKE_LOG_DIR="$(dirname -- "$SMOKE_LOG")"
    mkdir -p "$SMOKE_LOG_DIR"
    SMOKE_LOG="$(cd -- "$SMOKE_LOG_DIR" && pwd)/$(basename -- "$SMOKE_LOG")"
fi

if [[ "$MODE" == "efi" ]]; then
    cp -- "$OVMF_VARS" "$SMOKE_TMP/OVMF_VARS.fd"
fi

export MODE ISO SMOKE_TMP
export SMOKE_TIMEOUT="${SMOKE_TIMEOUT:-240}"
export SMOKE_SCREENDUMP_DIR="${SMOKE_SCREENDUMP_DIR:-}"
export SMOKE_LOG="${SMOKE_LOG:-}"
export QEMU_MEM="${QEMU_MEM:-2048}"
export OVMF_CODE="${OVMF_CODE:-}"
export OVMF_VARS_RUN="$SMOKE_TMP/OVMF_VARS.fd"

python3 - <<'PY'
from __future__ import annotations

import itertools
import os
import re
import select
import socket
import subprocess
import sys
import time
from pathlib import Path

CSI_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
OSC_RE = re.compile(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)")
STR_RE = re.compile(r"\x1b[P^_].*?(?:\x1b\\|\x07)", re.DOTALL)


def clean_serial(text: str) -> str:
    """Strip terminal control sequences (including shell-integration OSC 133)."""
    text = OSC_RE.sub("", text)
    text = STR_RE.sub("", text)
    text = CSI_RE.sub("", text)
    return text.replace("\r", "")


def main() -> int:
    mode = os.environ["MODE"]
    iso = os.environ["ISO"]
    tmp = Path(os.environ["SMOKE_TMP"])
    timeout_s = max(30, int(float(os.environ["SMOKE_TIMEOUT"])))
    mem = os.environ["QEMU_MEM"]
    screendump_dir = os.environ.get("SMOKE_SCREENDUMP_DIR", "")
    log_path = os.environ.get("SMOKE_LOG", "")

    serial_sock = tmp / "serial.sock"
    monitor_sock = tmp / "monitor.sock"
    qemu_log = tmp / "qemu.log"

    accel = "kvm" if os.access("/dev/kvm", os.W_OK) else "tcg"
    cpu = "host" if accel == "kvm" else "max"
    timeout_cmd = f"{timeout_s}s"
    qemu_cmd = [
        "qemu-system-x86_64",
        "-machine",
        f"q35,accel={accel}",
        "-cpu",
        cpu,
        "-m",
        mem,
        "-smp",
        "4",
        "-drive",
        f"file={iso},media=cdrom,if=ide",
        "-boot",
        "d",
        "-netdev",
        "user,id=net0",
        "-device",
        "virtio-net-pci,netdev=net0",
        "-vga",
        "std",
        "-display",
        "none",
        "-serial",
        f"unix:{serial_sock},server=on,wait=off",
        "-monitor",
        f"unix:{monitor_sock},server=on,wait=off",
        "-no-reboot",
    ]
    if mode == "efi":
        qemu_cmd.extend(
            [
                "-drive",
                f"if=pflash,format=raw,readonly=on,file={os.environ['OVMF_CODE']}",
                "-drive",
                f"if=pflash,format=raw,file={os.environ['OVMF_VARS_RUN']}",
            ]
        )
    cmd = [
        "timeout",
        "--foreground",
        "--kill-after=10s",
        timeout_cmd,
        *qemu_cmd,
    ]

    overall_deadline = time.time() + max(20, timeout_s - 5)
    transcript = bytearray()
    proc = None
    qlog = None
    ser = None
    mon = None
    check_failed = False
    marker_ids = itertools.count(1)

    def cleaned_since(start: int = 0) -> str:
        return clean_serial(transcript[start:].decode("utf-8", "replace"))

    def tail_text(limit: int = 4000) -> str:
        return cleaned_since()[-limit:]

    def connect_socket(path: Path, seconds: float = 20.0) -> socket.socket:
        end = min(time.time() + seconds, overall_deadline)
        while time.time() < end:
            if proc is not None and proc.poll() is not None:
                raise RuntimeError(
                    f"QEMU exited early with status {proc.returncode}"
                )
            try:
                sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                sock.settimeout(1.0)
                sock.connect(str(path))
                return sock
            except OSError:
                time.sleep(0.1)
        raise TimeoutError(f"socket did not appear: {path}")

    def read_serial(wait: float = 0.5) -> None:
        assert ser is not None
        readable, _, _ = select.select([ser], [], [], wait)
        if ser not in readable:
            return
        try:
            chunk = ser.recv(65536)
        except OSError:
            chunk = b""
        if not chunk:
            raise EOFError("serial connection closed")
        transcript.extend(chunk)

    def wait_for(
        pattern: str, seconds: float, label: str, start: int = 0
    ) -> str:
        regex = re.compile(pattern)
        end = min(time.time() + seconds, overall_deadline)
        while time.time() < end:
            text = cleaned_since(start)
            if regex.search(text):
                return text
            if proc is not None and proc.poll() is not None:
                raise RuntimeError(
                    f"QEMU exited with status {proc.returncode} while waiting for {label}"
                )
            try:
                read_serial(0.5)
            except EOFError:
                break
        raise TimeoutError(f"timed out waiting for {label}")

    def send(text: str) -> None:
        assert ser is not None
        ser.sendall(text.encode("utf-8"))

    def run(cmdline: str, seconds: float = 30.0) -> tuple[int, str]:
        marker_id = next(marker_ids)
        marker = f"LITHOS_SMOKE_{marker_id}"
        start = len(transcript)
        # Send the command and completion marker as one line: sudo and other
        # commands can otherwise consume or discard type-ahead sent while they
        # are still running. The marker is generated by printf so input echo
        # (if enabled) does not contain the complete marker string.
        send(
            f"{{ {cmdline}; }}; rc=$?; "
            f"printf '\\n{marker}:%s\\n' \"$rc\"\n"
        )
        regex = re.compile(rf"(?m)^{re.escape(marker)}:(\d+)$")
        end = min(time.time() + seconds, overall_deadline)
        while time.time() < end:
            text = cleaned_since(start)
            match = regex.search(text)
            if match:
                return int(match.group(1)), text[: match.start()]
            if proc is not None and proc.poll() is not None:
                raise RuntimeError(
                    f"QEMU exited with status {proc.returncode} while running: {cmdline}"
                )
            try:
                read_serial(0.25)
            except EOFError:
                break
        raise TimeoutError(f"timed out running command: {cmdline}")

    def check(label: str, passed: bool, detail: str = "") -> None:
        nonlocal check_failed
        if not passed:
            check_failed = True
        status = "PASS" if passed else "FAIL"
        suffix = f" ({detail})" if detail else ""
        print(f"[{status}] {label}{suffix}", flush=True)

    def command_check(
        label: str, cmdline: str, expected: str, seconds: float = 30.0
    ) -> None:
        rc, output = run(cmdline, seconds=seconds)
        check(label, rc == 0 and expected in output, f"rc={rc}")

    def screendump(name: str) -> None:
        if not screendump_dir or mon is None:
            return
        target = Path(screendump_dir) / f"{name}.ppm"
        if target.exists():
            target.unlink()
        try:
            mon.sendall(f"screendump {target}\n".encode("utf-8"))
        except OSError as exc:
            print(f"warning: could not request screendump: {exc}", file=sys.stderr)
            return
        end = time.time() + 5.0
        while time.time() < end:
            if target.exists() and target.stat().st_size > 0:
                print(f"Screenshot saved: {target}", flush=True)
                return
            time.sleep(0.05)
        print(f"warning: screendump did not create {target}", file=sys.stderr)

    try:
        qlog = open(qemu_log, "wb")
        proc = subprocess.Popen(cmd, stdout=qlog, stderr=subprocess.STDOUT)
        ser = connect_socket(serial_sock, 30.0)
        mon = connect_socket(monitor_sock, 15.0)

        print(
            f"Booting {Path(iso).name} in {mode.upper()} mode "
            f"(accel={accel}, ram={mem} MiB, timeout={timeout_s}s)...",
            flush=True,
        )

        wait_for(r"login: ", 180.0, "serial login prompt")
        print("Login prompt reached.", flush=True)

        send("lithos\n")
        wait_for(r"Password: ", 30.0, "password prompt")
        send("lithos\n")
        # Let login finish handing off to the interactive shell before typing.
        time.sleep(0.5)
        ready_start = len(transcript)
        # Disable tty echo and print a marker in one command; %s keeps the
        # echoed input line from containing the complete marker.
        send("stty -echo; printf '\\nLITHOS_READY_%s\\n' OK\n")
        wait_for(
            r"(?m)^LITHOS_READY_OK$", 60.0, "login shell", start=ready_start
        )
        check("serial login as lithos", True)

        command_check(
            "os-release identifies Lithos",
            "grep '^ID=lithos$' /etc/os-release",
            "ID=lithos",
        )
        command_check(
            "os-release reports version 0.2.0",
            "grep '^PRETTY_NAME=\"Lithos Linux 0.2.0\"$' /etc/os-release && "
            "grep '^IMAGE_VERSION=' /etc/os-release",
            "IMAGE_VERSION=0.2.0",
        )
        command_check(
            "live user is lithos",
            "id -un",
            "lithos",
        )
        command_check(
            "skel prompt is generic, not hardcoded to live user",
            "case \"$PS1\" in *'\\u'*) "
            "case \"$PS1\" in *'\\h'*) "
            "case \"$PS1\" in *lithos*) false;; *) echo PROMPT_OK;; esac;; "
            "*) false;; esac;; *) false;; esac",
            "PROMPT_OK",
        )
        command_check(
            "skel sysinfo function reports live details",
            "out=$(sysinfo 2>&1) && "
            "printf '%s\\n' \"$out\" | grep -q 'SYSTEM INFORMATION' && "
            "printf '%s\\n' \"$out\" | grep -q 'Lithos Linux 0.2.0' && "
            "printf '%s\\n' \"$out\" | grep -q 'GPU:' && echo SYSINFO_OK",
            "SYSINFO_OK",
        )
        command_check(
            "Neovim starts cleanly with skel config",
            "out=$(nvim --headless -c 'qa!' 2>&1); rc=$?; "
            "if [ \"$rc\" -eq 0 ] && [ -z \"$out\" ]; then echo NVIM_OK; "
            "else printf '%s\\n' \"$out\"; false; fi",
            "NVIM_OK",
        )
        command_check(
            "default target is graphical",
            "systemctl get-default",
            "graphical.target",
        )
        command_check(
            "SDDM service is active",
            "systemctl is-active --quiet sddm.service && echo SDDM_ACTIVE",
            "SDDM_ACTIVE",
        )
        # SDDM runs on the graphical VT; capture it once the service is up.
        time.sleep(1.0)
        screendump("sddm")
        command_check(
            "NetworkManager service is active",
            "systemctl is-active --quiet NetworkManager.service && echo NM_ACTIVE",
            "NM_ACTIVE",
        )
        command_check(
            "no failed systemd units",
            "out=$(systemctl --failed --no-legend --plain 2>/dev/null); "
            "if [ -z \"$out\" ]; then echo NO_FAILED_UNITS; "
            "else printf '%s\\n' \"$out\"; false; fi",
            "NO_FAILED_UNITS",
        )
        command_check(
            "passwordless sudo works for live user",
            "sudo -n true && echo SUDO_NOPASSWD_OK",
            "SUDO_NOPASSWD_OK",
        )
        command_check(
            "live pacman keyring initialized with Arch and Lithos keys",
            "for _ in $(seq 1 60); do "
            "state=$(systemctl show -p ActiveState --value pacman-init.service); "
            "sub=$(systemctl show -p SubState --value pacman-init.service); "
            "if [ \"$state\" = active ] && [ \"$sub\" = exited ]; then break; fi; "
            "sleep 1; done; "
            "test \"$state\" = active && test \"$sub\" = exited && "
            "sudo -n pacman-key --list-keys "
            "A47983A166F45DCE40B4F1023275A3B627D50F47 >/dev/null 2>&1 && "
            "echo LITHOS_KEYRING_OK",
            "LITHOS_KEYRING_OK",
            seconds=90.0,
        )
        command_check(
            "ISO installs all signed [lithos] packages",
            "pacman -Q lithos-keyring lithos-mirrorlist lithos-branding "
            "lithos-skel lithos-sddm-theme lithos-plymouth-theme "
            "lithos-desktop-kde lithos-hooks lithpkg >/dev/null && "
            "echo LITHOS_PACKAGES_OK",
            "LITHOS_PACKAGES_OK",
        )
        command_check(
            "ISO installs the refreshed 0.2.0-2 Lithos packages",
            "for p in lithos-branding lithos-skel lithos-sddm-theme "
            "lithos-plymouth-theme lithos-desktop-kde lithos-mirrorlist; do "
            "pacman -Q \"$p\" | grep -Fq ' 0.2.0-2' || exit 1; done; "
            "echo LITHOS_VERSIONS_OK",
            "LITHOS_VERSIONS_OK",
        )
        command_check(
            "live pacman config enables signed [lithos] repository",
            "grep -Eq '^\\[lithos\\]$' /etc/pacman.conf && "
            "grep -Eq 'SigLevel[[:space:]]*=[[:space:]]*Required DatabaseOptional' "
            "/etc/pacman.conf && "
            "grep -Eq '^Server[[:space:]]*=[[:space:]]*https://' "
            "/etc/pacman.d/lithos-mirrorlist && echo LITHOS_REPO_OK",
            "LITHOS_REPO_OK",
        )
        command_check(
            "shared assets are owned by [lithos] packages",
            "for f in /usr/bin/lithpkg /usr/share/sddm/themes/lithos/Main.qml "
            "/usr/share/plymouth/themes/lithos/lithos.script "
            "/usr/share/plymouth/themes/lithos/lithos.plymouth "
            "/usr/share/plasma/look-and-feel/org.lithos.desktop/metadata.json "
            "/usr/share/wallpapers/lithos/contents/images/1920x1080.png "
            "/usr/share/lithos/skel/.bashrc /usr/share/lithos/os-release "
            "/usr/share/pacman/keyrings/lithos.gpg "
            "/etc/pacman.d/lithos-mirrorlist; do "
            "pacman -Qo \"$f\" >/dev/null || exit 1; done; "
            "echo LITHOS_PROVENANCE_OK",
            "LITHOS_PROVENANCE_OK",
        )
        command_check(
            "live-only files and live SDDM hint stay outside [lithos] packages",
            "for f in /etc/sudoers.d/lithos "
            "/usr/share/sddm/themes/lithos/theme.conf.user "
            "/etc/systemd/system/pacman-init.service "
            "/etc/mkinitcpio.conf.d/archiso.conf; do "
            "if pacman -Qoq \"$f\" 2>/dev/null | "
            "grep -Eq '^(lithos-|lithpkg$)'; then exit 1; fi; done; "
            "grep -Fqx 'showLiveHint=true' "
            "/usr/share/sddm/themes/lithos/theme.conf.user && "
            "echo LITHOS_LIVE_ONLY_OK",
            "LITHOS_LIVE_ONLY_OK",
        )
        command_check(
            "lithpkg runs from /usr/bin/lithpkg",
            "test -x /usr/bin/lithpkg && test ! -e /usr/local/bin/lithpkg && "
            "lithpkg --version",
            "lithpkg ",
        )
        rc, output = run("lithpkg install foo.deb")
        check(
            "lithpkg rejects unsupported .deb packages cleanly",
            rc != 0
            and "not supported" in output.lower()
            and "debian" in output.lower(),
            f"rc={rc}",
        )
        command_check(
            "live pacman -Syu succeeds with signed [lithos] repository",
            "ok=0; for _ in 1 2 3; do "
            "out=$(sudo -n pacman -Syu --noconfirm 2>&1); rc=$?; "
            "printf '%s\\n' \"$out\"; "
            "if [ \"$rc\" -eq 0 ] && "
            "printf '%s\\n' \"$out\" | grep -q 'lithos'; then "
            "ok=1; break; fi; sleep 5; done; "
            "test \"$ok\" = 1 && echo PACMAN_SYU_OK",
            "PACMAN_SYU_OK",
            seconds=180.0,
        )

        if check_failed:
            print("QEMU smoke test FAILED.", file=sys.stderr)
            print("--- serial transcript tail ---", file=sys.stderr)
            print(tail_text(), file=sys.stderr)
            return 1
        print(f"QEMU smoke test passed ({mode.upper()}).", flush=True)
        if log_path:
            print(f"Serial transcript: {log_path}", flush=True)
        return 0
    except Exception as exc:  # noqa: BLE001 - report any smoke-test failure cleanly
        print(f"[FAIL] {exc}", file=sys.stderr)
        print("--- serial transcript tail ---", file=sys.stderr)
        print(tail_text(), file=sys.stderr)
        if qlog is not None:
            try:
                qlog.flush()
                qemu_tail = qemu_log.read_text(errors="replace")[-1500:]
                if qemu_tail.strip():
                    print("--- qemu log tail ---", file=sys.stderr)
                    print(qemu_tail, file=sys.stderr)
            except OSError:
                pass
        return 1
    finally:
        if ser is not None:
            try:
                ser.close()
            except OSError:
                pass
        if mon is not None:
            try:
                mon.sendall(b"quit\n")
            except OSError:
                pass
            try:
                mon.close()
            except OSError:
                pass
        if proc is not None:
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
        if qlog is not None:
            qlog.close()
        if log_path:
            try:
                Path(log_path).write_bytes(bytes(transcript))
            except OSError as exc:
                print(f"warning: could not write serial log: {exc}", file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main())
PY
