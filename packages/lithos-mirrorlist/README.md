# lithos-mirrorlist

Installs `/etc/pacman.d/lithos-mirrorlist` (marked in `backup` so pacman
preserves local administrator edits). The file is a placeholder pending Phase
1C repository hosting and intentionally has **no active `Server` lines**; do
not add fake or unreachable URLs.

After Phase 1C publishes official HTTPS mirrors, add their real entries to the
mirrorlist and wire a `[lithos]` section into pacman configuration using
`SigLevel = Required DatabaseOptional`. Until then, `iso/pacman.conf` still uses
only official Arch repositories.

## GitHub Releases URL shape and symlinks

GitHub Releases serves assets as **flat filenames** under
`https://github.com/<owner>/<repo>/releases/download/<tag>/<filename>`. It does
not support nested `/$repo/os/$arch` paths and does not preserve symlinks.

If Phase 1C uses GitHub Releases (ADR-0013):

- use a flat release URL as the `Server` base (for example with a release tag
  named `repo-$arch`: `https://github.com/uttampaliwal/lithos/releases/download/repo-$arch`);
- upload **regular-file copies** of `lithos.db`, `lithos.db.sig`, `lithos.files`,
  and `lithos.files.sig` — never only the `lithos.db -> lithos.db.tar.gz`
  style symlinks produced in the local repo directory.

If nested `/$repo/os/$arch` paths or symlink-preserving publishing are desired,
use a static/object-storage mirror instead.
