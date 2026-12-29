# Security Policy

## Scope

This policy covers Lithos Linux (`lithos` repository), its build scripts, package repository tooling, installer configuration, and official release ISOs/packages.

## Supported Versions

Lithos is currently in **pre-production Alpha** (`0.2.0` live ISO milestone). Only the latest commit on `master` receives fixes. Do not deploy the current Alpha ISO as a production workstation or server without completing the hardening milestones in [docs/ROADMAP.md](docs/ROADMAP.md).

## Known Security Posture (Current Alpha)

| Area | Current Status | Planned Fix |
|------|----------------|-------------|
| Live credentials | `lithos`/`lithos` and `root`/`lithos` with `NOPASSWD: ALL` for `wheel` (intentional on live ISO only); live-only overlay is isolated to the 13-file `iso/airootfs/` allowlist | Never copied to installed disk by the Phase 2 installer (installer checks still pending) |
| Package signatures | Remote repos (Arch + `[lithos]`) require `SigLevel = Required DatabaseOptional`; live `iso/airootfs/usr/share/lithos/config/pacman.conf` uses `LocalFileSigLevel = Optional` (no `TrustAll`); public `lithos-keyring` package and signed GitHub Releases `[lithos]` repo exist (refreshed 2026-12-29 with 22 assets, six `0.2.0-2` packages + three unchanged baseline packages); live `pacman-init.service` populates Arch + Lithos keys and minimal/full ISO QEMU BIOS/UEFI smoke passed (22 checks each, including no failed units and live `pacman -Syu`); ISO builds use a disposable public-only keyring (`scripts/prepare-build-keyring.sh`) and never need private signing keys | Verify offline backup/custody of the release secret key and revocation certificate; complete full Plasma-login and manual GRUB/Plymouth visual checks, and archive-level `namcap` follow-up (`lithos-branding` missing `hicolor-icon-theme` dependency) |
| Secure Boot | Not supported (disable in firmware to boot ISO) | `sbctl` / shim evaluation & signed UKI/bootloader plan in Phase 5 |
| Installed firewall | `firewalld` is the confirmed default for installed systems (ADR-0011), but is currently installed in `full` only and not enabled by default | Enable `firewalld` with safe desktop defaults in the installer (Phase 2/3) |
| MAC (AppArmor) | `apparmor` installed in `full` only, not configured | Evaluate default AppArmor profile vs simplicity ADR in Phase 3 |
| Disk encryption | Only via stock `archinstall` prompts | First-class LUKS2 encryption (with optional TPM2 unlock) in Calamares (Phase 2) |
| Release checksums | Local `sha256sum` via `make iso-info` | Automated SHA-256 + detached GPG signatures + reproducible build manifests in Phase 6 |

## Key Management Rules

1. **Private keys never enter git.** Signing keys for `[lithos]` pacman packages, ISO releases, and Secure Boot live exclusively in offline hardware-backed storage or protected CI secrets.
2. Public keys are distributed via the versioned `lithos-keyring` package and published fingerprints on the project release page.
3. Rotate signing keys immediately if compromise is suspected; follow a documented revocation/transition period in `lithos-keyring`.

## Reporting a Vulnerability

Do **not** open a public GitHub issue for exploitable security vulnerabilities (e.g., privilege escalation on installed systems, package signature bypass, installer command injection, compromised signing pipeline).

Report privately via GitHub Security Advisories on the repository (`https://github.com/uttampaliwal/lithos/security/advisories`) or contact the repository maintainer directly. Include:
- Affected component/file/commit
- Reproduction steps or proof of concept
- Potential impact and suggested mitigation (if known)
