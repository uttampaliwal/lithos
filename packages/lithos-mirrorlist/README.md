# lithos-mirrorlist

Installs `/etc/pacman.d/lithos-mirrorlist` (marked in `backup` so pacman
preserves local administrator edits) containing the official HTTPS
`[lithos]` repository mirror:

```text
Server = https://github.com/uttampaliwal/lithos/releases/download/repo-x86_64
```

The repository is enabled with `SigLevel = Required DatabaseOptional`; keys are
provided by `lithos-keyring`. Do not add HTTP or placeholder `Server` lines.

## GitHub Releases URL shape and symlinks

GitHub Releases serves assets as **flat filenames** under
`https://github.com/<owner>/<repo>/releases/download/<tag>/<filename>`. It does
not support nested `/$repo/os/$arch` paths and does not preserve symlinks. The
`Server` URL is therefore the flat release base URL above; pacman appends
`/lithos.db`, `/lithos.db.sig`, `/lithos.files`, and package filenames.

Release assets must be **regular-file copies** of `lithos.db`, `lithos.db.sig`,
`lithos.files`, and `lithos.files.sig` — never only the
`lithos.db -> lithos.db.tar.gz` style symlinks produced in the local repo
directory. Use `scripts/repo-publish-check.sh` on a `cp -L` staging directory
before publishing.

If multiple mirrors or nested `/$repo/os/$arch` paths are added later, keep
HTTPS-only entries and update `PKGBUILD`, `sha256sums`, and `.SRCINFO`.

Version `0.2.0-2` replaced the Batch 1B placeholder with the active GitHub
Releases mirror above. It was rebuilt/signed in a maintainer clean chroot,
published to the `repo-x86_64` GitHub release on 2026-12-29 after publication
preflight and remote byte/signature/DB verification, and the obsolete
`lithos-mirrorlist-0.2.0-1` archive and signature were removed. For future
version bumps, remove or supersede obsolete archives/signatures before
regenerating metadata and always run the safe-order runbook in
`docs/PHASE1C_CHECKLIST.md`.
