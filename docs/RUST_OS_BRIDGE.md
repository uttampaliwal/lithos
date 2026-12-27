# From-Scratch Rust OS Blueprint (`RUST_OS_BRIDGE.md`)

This document captures the technical plan for the **future completely from-scratch OS written in Rust**.

> **Important Repository Rule (ADR-0009)**:
> Do **not** build the scratch Rust OS inside the `lithos` Linux distro repo. Create a **separate repository** (e.g., `lithos-os` or `lithos-kernel`) once Lithos Linux reaches daily-driver usability (Phase 2 or Phase 3 in [ROADMAP.md](ROADMAP.md)).

---

## 1. Why Build Lithos Linux First?

Building a real Arch-based distro first gives you **concrete systems mastery and your own dev host** before writing a kernel from zero:
- Deep hands-on understanding of UEFI/BIOS boot flows, initramfs, GRUB/systemd-boot, GPT, FAT32 ESP, Btrfs/ext4, LUKS2, Plymouth/DRM/KMS, Wayland, PipeWire, systemd, `pacman`, ELF binaries, dynamic linking, and hardware quirks.
- A rock-solid daily-driver Linux workstation configured exactly for systems development (`rustup`, `qemu`, `gdb`, `lldb`, `ovmf`, `cargo`, `clang`, `lld`, `xorriso`, `mtools`).
- Disciplined engineering habits: CI, automated QEMU smoke tests, ADRs, security hygiene, honest verification.

---

## 2. Architecture Philosophy for the Rust OS

Choose your design consciously before writing `R0` (recommended defaults in bold):

| Axis | Options | Recommended Starting Point |
|------|---------|----------------------------|
| Target architecture | `x86_64`, `aarch64`, `riscv64` | **`x86_64` first** (best QEMU/GDB/docs ecosystem); keep arch code isolated in `arch/` for future ports |
| Kernel architecture | Monolithic vs Microkernel vs Hybrid | **Small modular microkernel or clean monolithic-with-trait-HAL** (microkernel teaches clean IPC/isolation; monolithic gets to GUI/apps faster) |
| Boot protocol | Limine, `bootloader` crate, custom UEFI stub | **Limine** (modern, clean 64-bit higher-half entry, framebuffer, memory map, SMP info, minimal boilerplate) or **custom UEFI `uefi-rs` loader** later |
| ABI / compatibility | POSIX subset vs brand-new native ABI | **Original clean Rust-first syscall ABI** (optionally add a thin POSIX/libc shim later if you want C/existing tool ports) |
| Unsafe discipline | Unrestricted vs audited | Strict `#![deny(unsafe_op_in_unsafe_fn)]` + mandatory `// SAFETY:` comments explaining every invariant |

### Suggested Separate Repo Layout (`lithos-os/`)

```text
lithos-os/
├── AGENTS.md                       # Kernel-specific invariants (unsafe, ABI, no_std)
├── Cargo.toml                      # Workspace root
├── .cargo/config.toml              # Custom target JSON, runner = qemu script
├── rust-toolchain.toml             # Pinned nightly/stable channel + rust-src + llvm-tools
├── kernel/
│   └── src/
│       ├── arch/x86_64/            # GDT, IDT, APIC, paging, context switch, syscall entry
│       ├── mm/                     # PMM (frame allocator), VMM, heap, COW/mmap
│       ├── sched/                  # Threads, processes, SMP runqueues, wait queues
│       ├── ipc/                    # Channels / messages / capabilities
│       ├── vfs/                    # VFS traits, ramfs, ext2/FAT32/custom FS
│       ├── drivers/                # Serial, PCI/PCIe, virtio-blk, virtio-net, virtio-gpu, xHCI
│       ├── net/                    # smoltcp integration or custom IPv4/TCP/UDP/DNS
│       └── syscall/                # Syscall dispatch + strict pointer validation
├── user/                           # Ring-3 userspace crates (libc/std-like runtime, shell, coreutils, compositor)
├── abi/                            # Shared syscall numbers, error codes, structs (no_std)
├── xtask/                          # Build, ISO creation, QEMU BIOS/UEFI, GDB, test runner
└── docs/                           # Memory map, syscall ABI spec, ADRs, benchmarks
```

---

## 3. Staged Milestones (R0 → R7)

Every milestone must boot and pass automated **QEMU serial tests** (`isa-debug-exit` + expected log assertions) before moving on.

| Stage | Goal | Key Deliverables | Exit Gate |
|-------|------|------------------|-----------|
| **R0 — Boot & Diagnostics** | Kernel runs on bare metal / QEMU UEFI | Limine or UEFI entry, COM1 serial logger, framebuffer panic screen, `xtask` build/run/test, CI running QEMU | Prints structured boot banner + runs in-kernel unit test suite via `xtask test` |
| **R1 — CPU & Interrupts** | Safe trap & hardware event handling | GDT/TSS (with IST for double fault), IDT, CPU exception handlers with stack traces, PIC disabled → Local APIC + IOAPIC, PIT/APIC timer, PS/2 keyboard (or virtio-input) | Survives deliberate exceptions cleanly; timer ticks accurately; keyboard echo works |
| **R2 — Memory Management** | Reliable virtual memory & heap | Frame allocator (buddy/bitmap from bootloader map), 4-level paging mapper/unmapper, higher-half kernel map, kernel heap (`linked_list_allocator` or slab), guard pages for kernel stacks | Stress test allocates/frees/maps/unmaps pages with zero leaks; stack overflow hits guard page |
| **R3 — ACPI, SMP & Scheduler** | Multi-core preemptive multitasking | ACPI RSDP/MADT/HPET parsing, AP startup via INIT-SIPI-SIPI, per-CPU data, spinlocks/mutexes (interrupt-safe!), preemptive round-robin/MLFQ scheduler, blocking sleep/wait queues | 4-core QEMU runs concurrent kernel threads communicating safely with no deadlocks/races |
| **R4 — Userspace & Syscalls** | Ring-3 isolation & real executables | `SYSCALL`/`SYSRET` setup, per-process page tables, strict user-pointer validation (SMAP/SMEP aware), ELF64 loader, basic `abi` crate + `user` runtime, `init` process + interactive serial shell | Ring-3 crash kills only that process, never panics kernel; user programs launch & exit cleanly |
| **R5 — Storage, VFS & IPC** | Persistent state & services | PCIe enumeration (MSI/MSI-X), `virtio-blk` (and later NVMe/AHCI), VFS layer, read/write FS (start with FAT32 or ext2, then design native FS if desired), IPC channels/pipes | Create/read/write/persist files across QEMU reboot; shell pipelines work over IPC |
| **R6 — Graphics & Desktop** | Native GUI environment | `virtio-gpu` / linear framebuffer driver, double-buffered software compositor (later GPU accel), font rasterizer, window protocol over IPC, graphical terminal + simple inspector app | Boots to usable graphical desktop with mouse/keyboard input and multiple windows |
| **R7 — Networking & Self-Hosting** | Real-world connected OS | `virtio-net` driver, TCP/IP stack (start with `smoltcp` to move fast, then replace pieces if desired), DNS/HTTP fetch, basic TLS/security model, capability/permission review, physical hardware boot (real UEFI laptop/PC) | Boots on real hardware, acquires DHCP, fetches over network, runs native dev tools |

---

## 4. Recommended Prerequisites & References

- *Writing an OS in Rust* (Philipp Oppermann) — foundational mental model for `no_std`, paging, interrupts, async
- *OSDev Wiki* — hardware specs (x86_64, APIC, ACPI, PCIe, NVMe, virtio, ELF, UEFI)
- *Intel® 64 and IA-32 Architectures Software Developer's Manual* (Vol. 3A System Programming)
- *VirtIO Specification v1.2* — cleanest driver hardware to implement first before real NVMe/Intel Wi-Fi
- *Limine Boot Protocol Specification* — modern, pragmatic bootloader
- Existing Rust OS references to study (not copy blindly): **Redox OS**, **Asterinas**, **Aero**, **Theseus**, **BlogOS**

---

## 5. Honest Reality Check

Writing a usable from-scratch OS (especially Wi-Fi, GPU acceleration, browsers, and full POSIX compatibility) is a **multi-year systems engineering journey**. Treating **Lithos Linux** as your shipped daily-driver platform and **Lithos-OS (Rust)** as a separate, milestone-gated R0→R7 systems engineering project lets you:
1. Actually **use and share a serious EndeavourOS/CachyOS-grade OS** within months.
2. Build deep kernel/boot/tooling mastery along the way.
3. Start the Rust kernel cleanly when ready — with zero architectural mess or half-finished rewrites.
