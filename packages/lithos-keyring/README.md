# lithos-keyring (specification only)

**Status: pending production key generation. No PKGBUILD or public key is
committed yet.** The repository must never contain private keys, revocation
certificates, passphrases, or placeholder/dev public keys.

## Required user action

Generate and back up the real Lithos release key **offline** (air-gapped
machine or dedicated offline environment), then provide only the exported
public key and its 40-hex fingerprint.

Suggested key shape:

- Primary/master key: certify-only, kept offline; used only to manage subkeys.
- Signing subkey: signs packages and the `[lithos]` database; use a limited
  validity (for example 1–2 years) and rotate with a new subkey as needed.
- No encryption subkey is required for package signing.

Exact offline steps (replace the identity and paths as appropriate):

```bash
export GNUPGHOME="$(mktemp -d)"
chmod 700 "$GNUPGHOME"

# 1. Create the offline primary key (certify-only).
gpg --quick-generate-key "Lithos Release Signing <release@lithos.invalid>" ed25519 cert never
gpg --list-keys --with-colons --fingerprint
# Record the 40-hex primary fingerprint as MASTER_FPR.

# 2. Add the signing subkey (for example 2-year expiry).
gpg --quick-add-key MASTER_FPR ed25519 sign 2y
gpg --list-keys --with-colons --fingerprint

# 3. Back up the private material and revocation certificate offline; this
#    copy must NEVER be committed to git or copied to a signing host unless a
#    deliberate release-signing workflow requires the subkey.
gpg --export-secret-keys --armor MASTER_FPR > /path/to/offline-backup/lithos-master.asc
gpg --output /path/to/offline-backup/lithos-revoke.asc --gen-revoke MASTER_FPR

# 4. Export ONLY the public key (master + subkeys) for packaging.
gpg --export MASTER_FPR > lithos.gpg
gpg --show-keys --with-fingerprint lithos.gpg
```

Provide the repository maintainer with:

1. `lithos.gpg` (binary public export of the master key and signing subkey).
2. `MASTER_FPR` and `SIGNING_FPR` (40 uppercase hex characters each).
   `MASTER_FPR` goes into `lithos-trusted` as `MASTER_FPR:4:` so subkey
   rotation remains seamless; `SIGNING_FPR` is for verification/documentation.
3. Confirmed key validity/user IDs and desired trusted key list.

Do not send the private key, passphrase, or revocation certificate.

## Package specification (once the public key exists)

Example layout for `packages/lithos-keyring/`:

- `lithos.gpg` — public key(s), installed to
  `/usr/share/pacman/keyrings/lithos.gpg`.
- `lithos-trusted` — `pacman-key` ownertrust lines. Put the offline master
  key fingerprint in this file, format `MASTER_FPR:4:` (40 uppercase hex
  characters followed by `:4:`). Locally signing the certify-only master key
  means signing-subkey rotations under the same master continue to validate
  without replacing the trusted file; do **not** list only `SIGNING_FPR:4:` or
  subkey rotation will break existing users' trust.
- `lithos-revoked` — revoked fingerprints (initially empty/comments only;
  append fingerprints whenever a key is revoked).
- `lithos-keyring.install` — similar to `archlinux-keyring`'s scriptlet: define
  a `populate_lithos()` helper that calls `usr/bin/pacman-key -l >/dev/null
  2>&1` first and only then runs `usr/bin/pacman-key --populate lithos`; guard
  both `post_install` (check `[ -x usr/bin/pacman-key ]`) and `post_upgrade`
  calls. Relative in-chroot paths and the `-l` check prevent failures when a
  keyring has not been initialized yet (for example during `pacstrap`).
- `PKGBUILD` — `depends=('pacman')`, `arch=('any')`, `backup=()`, installs the
  three keyring files under `/usr/share/pacman/keyrings/` plus the install
  scriptlet; `.SRCINFO` generated with `scripts/repo-build.sh --local --srcinfo`.

Sketch of the install scriptlet (use the real `lithos` name in place of
`archlinux` in `populate_lithos`):

```sh
#!/bin/sh

populate_lithos() {
	if usr/bin/pacman-key -l >/dev/null 2>&1; then
		usr/bin/pacman-key --populate lithos
	fi
}

post_install() {
	if [ -x usr/bin/pacman-key ]; then
		populate_lithos
	fi
}

post_upgrade() {
	populate_lithos
}
```

Once packaged, users (and the live/installer keyring setup) load the keyring
with:

```bash
sudo pacman-key --populate lithos
```

Verification before publishing `[lithos]`:

```bash
gpg --show-keys --with-fingerprint /usr/share/pacman/keyrings/lithos.gpg
sudo pacman-key --finger <FINGERPRINT>
```

Phase 1C will then enable the repository in pacman configuration with
`SigLevel = Required DatabaseOptional`, add the real HTTPS mirror URL to
`lithos-mirrorlist`, and sign packages/database with the signing subkey.
