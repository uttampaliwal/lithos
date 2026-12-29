# Lithos Documentation Index

One-stop documentation hub for **Lithos Linux** (and the handoff plan to the future separate **from-scratch Rust OS** project).

> **New here or an AI agent?** Start with [AGENTS.md](../AGENTS.md) first, then pick your reading path below.

## Core Strategy & Engineering Docs

| Document | Purpose |
|----------|---------|
| [AGENTS.md](../AGENTS.md) | Canonical rules, invariants, commands, known bugs, and Definition of Done for AI agents & contributors |
| [ROADMAP.md](ROADMAP.md) | Master phased plan: Alpha ISO → EndeavourOS/CachyOS-grade daily driver → separate scratch Rust OS |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Full audit of current codebase + exact bugs found + target monorepo structure + migration plan + subsystem designs |
| [DECISIONS.md](DECISIONS.md) | Architecture Decision Records (ADR-0001 to ADR-0016) explaining every major technical choice |
| [INSTALLER_DESIGN.md](INSTALLER_DESIGN.md) | Phase 2 installer design contract and Phase 2A foundation status: Calamares Offline/Online modes, Btrfs/LUKS2, bootloaders, snapshot rollback, firewalld, opt-in paru, and fail-closed live-cleanup verification |
| [CALAMARES_PACKAGING.md](CALAMARES_PACKAGING.md) | Phase 2A Calamares availability check, pinned upstream `v3.3.14` build plan/dependencies, maintenance burden, and Phase 2B clean-chroot packaging gates |
| [PHASE1C_CHECKLIST.md](PHASE1C_CHECKLIST.md) | Phase 1C switchover checklists: canonical-source flip, repo-aware clean-chroot builds, and `[lithos]` ISO wiring/verification |
| [STANDARDS.md](STANDARDS.md) | Standards for PKGBUILDs, Archiso, Bash, Python, QML, Calamares, boot/Btrfs, security, commits, and CI |
| [AI_GUIDE.md](AI_GUIDE.md) | How to collaborate effectively with AI coding agents (session startup, prompt templates, verification matrix) |
| [RUST_OS_BRIDGE.md](RUST_OS_BRIDGE.md) | Detailed technical roadmap for the future **from-scratch Rust OS** (separate repo, decoupled from Lithos Linux) |

## Operational Docs (Current Live ISO)

| Document | Purpose |
|----------|---------|
| [building.md](building.md) | Host prerequisites, `setup.sh` (`scripts/setup-host.sh`), `iso/` profile layout, `[lithos]` repo/build-only keyring workflow, `make build`, variants, `WORK_DIR`, static checks |
| [live-environment.md](live-environment.md) | Booting (USB/Ventoy), live credentials, SDDM/Plasma 6 Wayland, enabled services, `lithpkg`, `archinstall` |
| [testing.md](testing.md) | QEMU BIOS/UEFI boot testing, automated serial smoke test, verification checklist, headless/serial debugging |

## Governance Docs

| Document | Purpose |
|----------|---------|
| [CONTRIBUTING.md](../CONTRIBUTING.md) | Branching, PR checklist, licensing, architecture change process |
| [SECURITY.md](../SECURITY.md) | Current Alpha security posture, key management rules, vulnerability reporting |
| [LICENSE](../LICENSE) | GNU GPL v3.0-only |

## Reading Paths

- **AI coding agent starting a task**: `AGENTS.md` → `docs/AI_GUIDE.md` → relevant section of `docs/ARCHITECTURE.md` or `docs/ROADMAP.md`
- **Building & testing today's ISO**: `docs/building.md` → `docs/testing.md` → `docs/live-environment.md`
- **Installer work (Phase 2A/2B)**: `docs/INSTALLER_DESIGN.md` → `installer/README.md` → `docs/CALAMARES_PACKAGING.md` → `docs/STANDARDS.md`
- **Designing a new subsystem (repo, installer, kernel, desktop)**: `docs/DECISIONS.md` → `docs/ARCHITECTURE.md` → `docs/STANDARDS.md`
- **Planning the long-term Rust OS**: `docs/ROADMAP.md` (Exit Gate) → `docs/RUST_OS_BRIDGE.md`
