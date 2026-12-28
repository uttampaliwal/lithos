# lithos-skel

Ships the shared Lithos user dotfiles under `/usr/share/lithos/skel/`:

- `.bashrc`
- `.config/alacritty/alacritty.toml`
- `.config/kdeglobals`
- `.config/kitty/kitty.conf`
- `.config/micro/settings.json`
- `.config/micro/colorschemes/lithos-cyberpunk.micro`
- `.config/nvim/init.lua`
- `.local/share/color-schemes/LithosCyberpunk.colors`

## Why `/usr/share/lithos/skel/`?

`/etc/skel/.bashrc` is owned by the `bash` package and `/etc/skel/` itself is
owned by `filesystem`. This package deliberately owns neither, so installing
it never conflicts with base packages or `pacman -Syu`.

## Deployment

- **Live ISO:** `iso/airootfs/root/customize_airootfs.sh` copies
  `/usr/share/lithos/skel/.` into `/etc/skel/` and the live user's home
  (`/home/lithos/`).
- **Installed systems (Phase 2 installer):** the Calamares post-install steps
  copy `/usr/share/lithos/skel/.` into each newly created user's home (and
  optionally `/etc/skel/` for future accounts). Existing user files are never
  overwritten silently; merge or offer a template/backup choice instead.

All source files live directly in this package directory as regular files;
there are no package-local symlinks or duplicate copies under `iso/airootfs/`.
The live ISO installs this package from the signed `[lithos]` repository and
`customize_airootfs.sh` copies `/usr/share/lithos/skel/.` into `/etc/skel/`
and `/home/lithos/`.
