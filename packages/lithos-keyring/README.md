# lithos-keyring

Public pacman keyring package for the signed `[lithos]` repository.

Only public keyring material is committed to this repository. Private keys,
passphrases, and revocation certificates must remain offline and must never be
committed or shared. The package is built and tested, `lithos-mirrorlist`
points at the public GitHub Releases `repo-x86_64` repository, and the ISO
build/live configurations enable `[lithos]` with
`SigLevel = Required DatabaseOptional`. The signed repository was refreshed on
2026-12-29 with the combined Phase 1C + Riven Crest `0.2.0-2` release train;
both the minimal and full serial ISOs passed the 22-check QEMU BIOS/UEFI smoke
tests, including live `pacman -Syu` syncing the signed `[lithos]` repository.
Offline secret-key/revocation custody verification, full Plasma-login/manual
visual checks, and archive-level `namcap` follow-ups remain pending (see
`docs/PHASE1C_CHECKLIST.md`).

## Release key

| Item | Value |
|------|-------|
| Identity | `Lithos Release Signing <release@lithos.invalid>` |
| Master key (certify-only; keep offline) | `A47983A166F45DCE40B4F1023275A3B627D50F47` (`ed25519`, no expiry) |
| Signing subkey (use only in signing workflow) | `B844C3EE96D7A210443B48417F863EF91417BE21` (`ed25519`, expires `2028-12-27`) |
| Public export | `lithos.gpg` (binary OpenPGP public key containing master + signing subkey) |
| Pinned ownertrust | `lithos-trusted` → `A47983A166F45DCE40B4F1023275A3B627D50F47:4:` |
| Revoked keys | `lithos-revoked` (initially empty) |

Commit `lithos.gpg`, `lithos-trusted`, `lithos-revoked`, `PKGBUILD`,
`lithos-keyring.install`, and the generated `.SRCINFO`. Never commit
`lithos-master.asc`, `lithos-revoke.asc`, or any other private material.

## Key ceremony (offline generation and backup)

Generate and back up the release key **offline** (air-gapped machine or a
dedicated offline environment), and keep the certify-only master key off signing
hosts. This is the ceremony used for future rotations and regenerations;
replace the identity, fingerprints, and backup path as appropriate. These
commands assume GnuPG 2.4+.

```bash
umask 077
export GNUPGHOME="$(mktemp -d)"
chmod 700 "$GNUPGHOME"

# 1. Create the certify-only primary key (no expiry).
gpg --quick-generate-key "Lithos Release Signing <release@lithos.invalid>" ed25519 cert never

# Record the 40-hex primary fingerprint and verify the [C] usage.
gpg --list-keys --with-fingerprint
MASTER_FPR=$(gpg --list-keys --with-colons --fingerprint "Lithos Release Signing" |
  awk -F: '/^fpr:/ {print $10; exit}')
printf 'MASTER_FPR=%s\n' "$MASTER_FPR"
gpg --quick-add-key "$MASTER_FPR" ed25519 sign 2y

# Record the signing subkey fingerprint (the fpr immediately after the sub record).
gpg --list-keys --with-fingerprint --with-subkey-fingerprint "$MASTER_FPR"
SIGNING_FPR=$(gpg --list-keys --with-colons --fingerprint "$MASTER_FPR" |
  awk -F: '$1 == "sub" {seen=1; next} seen && $1 == "fpr" {print $10; exit}')
printf 'SIGNING_FPR=%s\n' "$SIGNING_FPR"

# 2. Back up private material and a revocation certificate to secure offline
#    media. Replace /run/media/offline/lithos-backup with a real mounted path;
#    do not use a placeholder path or a copy that stays on the signing host.
BACKUP_DIR=/run/media/offline/lithos-backup
mkdir -p -m 700 "$BACKUP_DIR"
gpg --export-secret-keys --armor "$MASTER_FPR" > "$BACKUP_DIR/lithos-master.asc"
gpg --output "$BACKUP_DIR/lithos-revoke.asc" --gen-revoke "$MASTER_FPR"
chmod 600 "$BACKUP_DIR/lithos-master.asc" "$BACKUP_DIR/lithos-revoke.asc"

# 3. Export ONLY the public key (master + signing subkey) for packaging.
gpg --export "$MASTER_FPR" > "$BACKUP_DIR/lithos.gpg"
gpg --show-keys --with-fingerprint --with-subkey-fingerprint "$BACKUP_DIR/lithos.gpg"

# 4. Once the offline backups are verified, remove the temporary keyring.
gpgconf --kill all
rm -rf -- "$GNUPGHOME"
```

`--gen-revoke` is interactive: confirm creation and choose a reason code
(typically `0 = No reason specified`). Verify the offline backup by restoring
it into a disposable GPG home and checking that both the primary `[C]` key and
the `[S]` signing subkey are present. Do not paste, commit, or upload
`lithos-master.asc` or `lithos-revoke.asc`.

## Installed files

| File | Purpose |
|------|---------|
| `/usr/share/pacman/keyrings/lithos.gpg` | Public master key and signing subkey(s) |
| `/usr/share/pacman/keyrings/lithos-trusted` | `pacman-key` ownertrust pinned to the certify-only master fingerprint (`:4:`) |
| `/usr/share/pacman/keyrings/lithos-revoked` | Revoked-key fingerprints, one 40-hex fingerprint per line |

`lithos-keyring.install` is embedded as the package install scriptlet. It
defines `populate_lithos()`, which calls
`usr/bin/pacman-key -l >/dev/null 2>&1` first and only then runs
`usr/bin/pacman-key --populate lithos`. Both `post_install` (after checking
`[ -x usr/bin/pacman-key ]`) and `post_upgrade` use that guard so installs or
upgrades in a chroot/`pacstrap` where the keyring has not been initialized do
not fail.

Users and the live/installer keyring setup can populate the keyring with:

```bash
sudo pacman-key --populate lithos
```

Verify the installed public key and trust entry:

```bash
gpg --show-keys --with-fingerprint --with-subkey-fingerprint \
  /usr/share/pacman/keyrings/lithos.gpg
sudo pacman-key --finger A47983A166F45DCE40B4F1023275A3B627D50F47
```

## Trust, rotation, and revocation policy

- **Why pin the master:** `lithos-trusted` trusts the certify-only master
  fingerprint (`A47983A166F45DCE40B4F1023275A3B627D50F47:4:`). New signing
  subkeys certified by that master remain trusted after a keyring update, so
  routine signing-subkey rotation does not require re-trusting a new root.
  Do not pin only the signing subkey fingerprint.
- **Routine rotation:** Before the signing subkey expires, add a new signing
  subkey under the offline master, export the updated public key to
  `lithos.gpg`, bump `pkgrel`, regenerate `.SRCINFO`, and publish the updated
  `lithos-keyring`.
- **Revocation:** Revoke a compromised or superseded key/subkey with the
  offline master key, append its 40-hex fingerprint to `lithos-revoked`, and
  update `lithos.gpg`/`lithos-trusted` as needed. Keep `lithos-revoked` to one
  fingerprint per line with no comments or blank lines (`pacman-key` passes
  each line to GPG). Bump `pkgrel` and publish the new keyring immediately;
  publish a new signing subkey before signing further repository updates.
- **Offline custody:** Keep the master secret key and a revocation certificate
  backed up offline and separate from signing hosts. Signing workflows use only
  the signing subkey (`LITHOS_GPG_KEY=B844C3EE96D7A210443B48417F863EF91417BE21`).
- **No secrets in git:** Do not commit private keys, passphrases, or revocation
  certificates. Build and verification hosts only need this public keyring.

## Building and verification

```bash
# Local package build and namcap check
scripts/repo-build.sh --local lithos-keyring
namcap packages/lithos-keyring/*.pkg.tar.*   # or the archive in --repo-dir

# Offline unit tests
pytest -q tests/unit/test_lithos_keyring.py

# Disposable keyring population test (root required; or use `unshare -r`)
tmp=$(mktemp -d)
pacman-key --gpgdir "$tmp/gnupg" --init
pacman-key --gpgdir "$tmp/gnupg" \
  --populate-from packages/lithos-keyring --populate lithos
pacman-key --gpgdir "$tmp/gnupg" --finger lithos
rm -rf "$tmp"
```

The repository is enabled in `iso/pacman.conf` and the live
`/usr/share/lithos/config/pacman.conf` with
`SigLevel = Required DatabaseOptional`; `lithos-mirrorlist` carries the HTTPS
GitHub Releases mirror URL. `scripts/prepare-build-keyring.sh` creates a
disposable build-only pacman keyring containing the Arch Linux public keys and
this package's public Lithos key (plus an ephemeral local pacman master key),
and `scripts/build-iso.sh` passes the resulting temporary configuration to
`mkarchiso` so no production signing key is required for builds. Packages and
database metadata are signed only in the maintainer's signing workflow with the
signing subkey.
