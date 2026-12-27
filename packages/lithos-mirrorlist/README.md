# lithos-mirrorlist

Installs `/etc/pacman.d/lithos-mirrorlist` (marked in `backup` so pacman
preserves local administrator edits). The file is a placeholder pending Phase
1C repository hosting and intentionally has **no active `Server` lines**; do
not add fake or unreachable URLs.

After Phase 1C publishes official HTTPS mirrors, add their real entries to the
mirrorlist and wire a `[lithos]` section into pacman configuration using
`SigLevel = Required DatabaseOptional`. Until then, `iso/pacman.conf` still uses
only official Arch repositories.
