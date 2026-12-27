# Contributing to Lithos

Thank you for helping build Lithos Linux. Before submitting changes, read [AGENTS.md](AGENTS.md) and [docs/STANDARDS.md](docs/STANDARDS.md).

## Workflow

1. **Pick a tracked item** from [docs/ROADMAP.md](docs/ROADMAP.md) or open an issue describing the problem and acceptance criteria.
2. **Branch from `master`** using descriptive names:
   - `feat/<short-name>`
   - `fix/<short-name>`
   - `pkg/<package-name>`
   - `docs/<short-name>`
   - `chore/<short-name>`
3. **Keep changes focused**: avoid mixing unrelated refactors, asset churn, or package upgrades with functional fixes.
4. **Follow PKGBUILD-first architecture** (Phase 1+): do not add installed-system features directly as loose blobs in `iso/airootfs/`.
5. **Run checks before opening a PR**:
   - `make check`
   - `make check-packages` (when modifying package lists)
   - `make build VARIANT=minimal` and QEMU BIOS/UEFI smoke checks (when changing boot, kernel, Plymouth, SDDM, Plasma, services, or installer)
6. **Use Conventional Commits**: `<type>(<scope>): <imperative summary>`.
7. **Update documentation** whenever behavior, commands, credentials, or layout change.

## Pull Request Checklist

- [ ] Linked issue or roadmap milestone
- [ ] Passes `make check` (attach output if relevant)
- [ ] No live-only files (`NOPASSWD` sudo, `lithos:lithos` user, `archiso` hooks) leaked into installed-system packages/configs
- [ ] No private keys, tokens, or unverified third-party binaries
- [ ] Docs updated honestly (mark unverified hardware/QEMU items explicitly)

## Architecture Changes

Changes that alter base distro policy, package repo strategy, bootloader defaults, installer engine, or security posture require an ADR entry in [docs/DECISIONS.md](docs/DECISIONS.md).

## License

By contributing, you agree that your contributions are licensed under **GPL-3.0-only** (see [LICENSE](LICENSE)).
