# AI Collaboration Playbook (`AI_GUIDE.md`)

This repo is intentionally designed to be **AI-friendly and self-documenting** so any AI coding agent (Antigravity, Claude Code, Codex, Cursor, etc.) can get up to speed accurately in one pass without guessing or hallucinating.

---

## 1. Session Startup Checklist (For AI Agents)

At the start of every task:
1. Read [AGENTS.md](../AGENTS.md) completely.
2. Check current state: `git status`, `git log -n 5 --oneline`, and verify whether an ISO build is actively running in `/var/tmp/lithos-work`.
3. Identify the active **Phase & Exit Gate** in [ROADMAP.md](ROADMAP.md).
4. Read only the subsystem doc you need ([ARCHITECTURE.md](ARCHITECTURE.md), [DECISIONS.md](DECISIONS.md), [STANDARDS.md](STANDARDS.md), or [RUST_OS_BRIDGE.md](RUST_OS_BRIDGE.md)).
5. State a short plan before editing multiple files; ask concise clarifying questions if requirements are ambiguous.

---

## 2. Reusable Prompt Templates (For the User)

Copy-paste these prompts when starting a new AI session on Lithos:

### Fix a Bug / Phase 0 Cleanup
> Follow `AGENTS.md` and `docs/ARCHITECTURE.md §2`. Fix audit bug(s) #<N>. Keep changes minimal, run `make check` and relevant parsers/tests, update docs if behavior changes, and report clearly what was verified vs. unverified.

### Implement a New Package (`PKGBUILD`)
> Follow `AGENTS.md`, `docs/DECISIONS.md` (ADR-0001, ADR-0002), and `docs/STANDARDS.md §1`. Create `packages/<name>/PKGBUILD` with accurate Arch dependencies, license, `sha256sums`, and clean install paths. Validate syntax and `namcap` (if installed). Do not touch live-only files unless requested.

### Build an Installer / Calamares Module
> Follow `AGENTS.md`, `docs/DECISIONS.md` (ADR-0003, ADR-0004, ADR-0007), and `docs/STANDARDS.md §6`. Implement `<module>` under `installer/calamares/`. Explicitly verify that no live-only credentials, `NOPASSWD` sudo, `pacman-init`, or `TrustAll` configs leak onto the target disk.

### Review & Audit PR / Branch
> Review `git diff master...HEAD` against `AGENTS.md`, `SECURITY.md`, and `docs/STANDARDS.md`. Look specifically for: leaked live-only configs, unverified package names, shell quoting bugs, broken JSON/TOML/QML, missing tests, and overclaimed docs. Report findings by severity with file paths and line numbers.

### Start a Rust OS Session (Later, in Separate Repo!)
> Switch to the separate `lithos-os` repository. Follow `docs/RUST_OS_BRIDGE.md` milestone `<R0..R7>`. Keep changes strictly `no_std`, minimal unsafe with `// SAFETY:` comments, and verify boot/tests in QEMU with serial output.

---

## 3. Common AI Failure Modes (Prevent These!)

| Trap | Why it happens | Required Guard |
|------|----------------|----------------|
| Hallucinating Arch package names | Training data staleness / AUR vs official confusion | Verify with `pacman --config iso/pacman.conf -Si <pkg>` or `make check-packages` |
| Adding `NOPASSWD` or `lithos:lithos` to installed configs | Mixing live ISO files with installer files | Enforce ADR-0007 live-vs-installed boundary |
| Cargo-cult kernel/`sysctl` tweaks | Copying blog posts without measurements | Require benchmark script + before/after data (ADR-0008) |
| Moving `iso/airootfs/` while `mkarchiso` is running | Not checking active work directory | Check `git status` + `/var/tmp/lithos-work` before structural edits |
| Marking roadmap items `[x]` on code-only edits | Skipping QEMU/hardware verification | Only check off after running & reporting real verification |
| Mixing Rust `no_std` kernel experiments into this repo | Same project name ("Lithos") | Enforce ADR-0009 (separate repo!) |
| Writing non-JSON into `.json` or breaking QML API | Not validating with real parser | Always validate syntax (Python `json`/`tomllib`, `qmllint`, `grub-script-check`, `bash -n`) |

---

## 4. Verification Matrix

| Change Type | Minimum Verification Required |
|-------------|-------------------------------|
| Docs only (`*.md`) | Check relative links exist, `git diff` clean |
| Shell script | `bash -n`, `shellcheck` (if available) |
| Python (`lithpkg`, helpers) | `ast.parse`, `pytest` (`make test-unit`), CLI smoke (`--version`, `--help`) |
| Dotfiles / configs | Parse with real tool (`json.tool`, `tomllib`, etc.) |
| Package lists | `make check` + `make check-packages` |
| GRUB / Syslinux | `grub-script-check` + QEMU BIOS/UEFI boot |
| SDDM / Plymouth / Plasma | `qmllint` + QEMU boot screenshot/visual verification |
| Automated boot smoke | Build ISO with `console=ttyS0`; run `scripts/qemu-smoke.sh bios` and `scripts/qemu-smoke.sh efi` |
| Installer / partitioning | Automated QEMU UEFI + BIOS install + post-install invariant checks |
| Repo / signing (`packages/`) | Clean chroot build + `namcap` + `pacman -Syu` signature test |

---

## 5. Session Handoff Format (For AI Agents)

At the end of every substantive session, include:
1. **Summary of changes** (bullet list with file links)
2. **Verification run** (exact commands + pass/fail result)
3. **Not verified** (e.g., physical hardware, full ISO rebuild, synced `pacman -Si`)
4. **Risks / Open questions** (decisions needing user input)
5. **Recommended next step** (pointing to the next item in `docs/ROADMAP.md`)
