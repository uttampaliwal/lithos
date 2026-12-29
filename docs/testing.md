# Testing in QEMU

The repository provides Make targets for BIOS and UEFI boot tests.

## Prerequisites

- `qemu-desktop` (or another QEMU system x86_64 build with a display backend)
- `edk2-ovmf` for UEFI tests
- `/dev/kvm` writable for hardware acceleration (optional; without it QEMU uses
  slow software emulation)

The Makefile uses the 4 MiB OVMF images:

- `/usr/share/edk2/x64/OVMF_CODE.4m.fd`
- `/usr/share/edk2/x64/OVMF_VARS.4m.fd`

The VARS image is copied to `$(WORK_DIR)/OVMF_VARS.4m.fd` for each run so the
firmware's NVRAM can be modified without touching the packaged file.

## Run the tests

```bash
# BIOS boot (default 4 GiB RAM, 4 vCPUs)
make test-bios

# UEFI boot
make test-efi

# Shortcut for BIOS
make test
```

Set `ISO=/path/to/other.iso` to test a specific image, or override hardware:

```bash
make test-bios QEMU_MEM=8192 QEMU_SMP=8
make test-efi OVMF_CODE=/path/to/OVMF_CODE.4m.fd OVMF_VARS=/path/to/OVMF_VARS.4m.fd
```

The Makefile detects KVM and available display backends. If only the headless
`none` display backend is available, QEMU runs with `-display none -serial stdio`.
You can pass extra QEMU arguments with `QEMU_EXTRA`, for example to use VNC:

```bash
make test-bios QEMU_DISPLAY=none QEMU_EXTRA="-vnc 127.0.0.1:1"
```

## Automated serial smoke test

`scripts/qemu-smoke.sh` boots an ISO headlessly in QEMU, connects to the serial
console, logs in as `lithos` / `lithos`, and checks basic live-system health
(`/etc/os-release` identity and `0.2.0` version, live user, generic skel prompt,
`sysinfo`, headless Neovim startup, `graphical.target`, SDDM, NetworkManager,
no failed systemd units, `lithpkg` at `/usr/bin/lithpkg` with no
`/usr/local/bin/lithpkg` copy, passwordless `sudo -n true`, clean rejection of
unsupported `.deb` packages, initialized live pacman keyring with the pinned
Lithos key after waiting for `pacman-init.service` to reach `active (exited)`,
live `sudo -n pacman -Syu --noconfirm` syncing the signed `[lithos]`
repository, all nine `[lithos]` packages installed including six `0.2.0-2`
versions, live `[lithos]` pacman config/mirrorlist, package provenance via
`pacman -Qo`, and live-only exclusion/`showLiveHint=true` checks). When
`SMOKE_SCREENDUMP_DIR` is set, it captures `sddm.ppm` after `sddm.service` is
confirmed active. Both `VARIANT=minimal` and `VARIANT=full` ISOs passed all 22
checks in BIOS and UEFI modes on 2026-12-29.

The ISO must include `console=ttyS0` in its boot configuration. Rebuild it with
a serial-enabled kernel command line first:

```bash
make build KERNEL_PARAMS="quiet splash cow_spacesize=50% console=ttyS0"
scripts/qemu-smoke.sh bios
scripts/qemu-smoke.sh efi
```

To build the full variant without overwriting the minimal ISO in `out/`:

```bash
make build VARIANT=full OUT_DIR=out/full \
  KERNEL_PARAMS="quiet splash cow_spacesize=50% console=ttyS0"
scripts/qemu-smoke.sh bios out/full/lithos-0.2.0-x86_64.iso
scripts/qemu-smoke.sh efi out/full/lithos-0.2.0-x86_64.iso
```

Pass an explicit ISO path as the second argument, especially when `out/`
contains more than one ISO. The script copies `OVMF_VARS` to a temporary
directory for UEFI runs, applies a timeout, and fails fast with rebuild guidance
if the ISO lacks `console=ttyS0`. Optional environment variables:

- `SMOKE_TIMEOUT` — total QEMU timeout in seconds (default `240`)
- `SMOKE_SCREENDUMP_DIR` — save a PPM screenshot of the SDDM greeter after `sddm.service` is active
- `SMOKE_LOG` — save the serial transcript
- `QEMU_MEM` — guest RAM in MiB (default `2048`)
- `OVMF_CODE`, `OVMF_VARS` — override the 4 MiB OVMF firmware paths

## What to verify

For both BIOS and UEFI boots:

1. The Lithos-branded Syslinux or GRUB boot menu appears, with boot and
   `nomodeset` entries and a shutdown/reboot option.
2. The kernel boots with `quiet splash`; Plymouth shows the Lithos boot theme.
3. SDDM shows the Lithos login screen with background, logo, clock, user list,
   and password field.
4. Log in as `lithos` with password `lithos`.
5. A Plasma 6 Wayland session starts.
6. `sudo -n true` succeeds without a password for `lithos`.
7. `sysinfo` prints OS, version, and GPU details, the prompt uses the generic
   `user@host` layout, and `nvim --headless -c 'qa!'` exits cleanly.
8. `lithpkg --version`, `lithpkg info bash`, and `lithpkg doctor` run inside the
   live environment; `lithpkg install foo.deb` is rejected with a clear message.
9. `lithos-install --help` (or `sudo archinstall --help`) launches the
   installer entry point.

The minimal variant does not install `micro`; the full variant does. The skel
micro settings and colorscheme are validated against Arch `micro` 2.0.15 with
no configuration warnings.

You can also inspect the ISO without booting it:

```bash
make iso-info
xorriso -indev out/lithos-0.2.0-x86_64.iso -report_el_torito plain
```

## Debugging tips

- Add a serial console to the kernel command line at build time:
  `make build KERNEL_PARAMS="quiet splash cow_spacesize=50% console=ttyS0"`. Then run QEMU with
  `-serial stdio` (or capture the serial output with `-serial file:...`).
- For a headless environment, QEMU's monitor can take screenshots and send
  key presses:
  `-monitor unix:/tmp/qemu-monitor.sock,server,nowait` then use `socat` or
  `nc -U` with monitor commands such as `screendump /tmp/screen.ppm`.
- If the ISO does not boot, inspect `out/` contents and check the mkarchiso log.
- Ensure `WORK_DIR` is not a small tmpfs; `/var/tmp` is a better default than
  `/tmp` on many systems.
- If KVM is unavailable, force software emulation with `QEMU_ACCEL=tcg` (the
  Makefile normally detects this automatically, but it may be slow).
- To change the default QEMU VGA device, pass `QEMU_VGA=std` or another device
  supported by your QEMU build.
