# Lithos

A futuristic Linux distribution based on Arch Linux, designed for speed, beauty, and universal package management.

## Features

- **Latest Kernel**: Always up-to-date with Arch Linux base
- **Modern Desktop**: KDE Plasma 6 with cyberpunk theming
- **Universal Packages**: Support for pacman, Flatpak, and Snap
- **Fast Boot**: Optimized for quick startup and responsive performance
- **Beautiful UI**: Custom cyberpunk aesthetic with neon colors
- **Wayland**: Modern display protocol for better performance
- **Minimal**: No bloat, only what you need

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Lithos Architecture                       │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌──────────────┐     ┌──────────────┐     ┌──────────────┐ │
│  │  Arch Linux  │ ──► │    Lithos    │ ──► │   YOUR       │ │
│  │   (Base)     │     │   Customized │     │   BRAND      │ │
│  └──────────────┘     └──────────────┘     └──────────────┘ │
│                                                              │
│  - Latest kernel    - KDE Plasma 6      - Custom branding   │
│  - Rolling release  - Cyberpunk theme   - Unique identity   │
│  - Minimal base     - Universal pkgs    - Your name         │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

## Quick Start

### Prerequisites

- Arch Linux or Manjaro build system
- 20GB free disk space
- 4GB RAM minimum (8GB recommended)
- Internet connection

### Build ISO

```bash
# Install dependencies
./setup.sh

# Build ISO
make build

# Test in QEMU
make test
```

### Use Package Manager

```bash
# Install from pacman (native)
lithpkg install firefox

# Install from Flatpak
lithpkg flatpak install org.mozilla.firefox

# Install from Snap
lithpkg snap install code --channel=stable

# Search for packages
lithpkg search text editor

# Show package info
lithpkg info neovim
```

## Project Structure

```
lithos/
├── profiledef.sh          # archiso profile definition
├── pacman.conf            # Build-time pacman config
├── packages.x86_64        # Package list for ISO
├── airootfs/              # Live filesystem overlay
│   └── etc/
│       ├── pacman.conf    # Live environment pacman config
│       ├── sddm.conf      # Display manager config
│       └── skel/          # Default user configs
├── grub/                  # GRUB boot config
├── syslinux/              # Syslinux boot config (BIOS)
├── tools/
│   └── lithpkg/           # Universal package manager
├── docs/                  # Documentation
├── Makefile               # Build automation
├── setup.sh               # Quick setup script
├── README.md              # This file
└── LICENSE                # GPL v3
```

## Flavours (Planned)

1. **Minimal** (Current) - Clean, fast, KDE Plasma 6
2. **Hyprland** - Tiling Wayland compositor (advanced)
3. **COSMIC** - System76's new DE (Rust-based)
4. **Immutable** - Read-only root with atomic updates
5. **AI-Integrated** - Built-in AI assistant

## Package Format: LPK

Lithos Package (LPK) is a universal format that can:

1. **Native pacman packages** - First-class support
2. **Flatpak** - Containerized applications
3. **Snap** - Universal packages
4. **Debian packages** - Via debtap conversion
5. **RPM packages** - Via rpmextract conversion

## Why Arch Linux?

| Feature | Arch | Ubuntu | Fedora |
|---------|------|--------|--------|
| Latest kernel | ✅ Yes | ❌ LTS only | ⚠️ 6 months |
| Package freshness | ✅ Rolling | ❌ Stable | ⚠️ Semi-rolling |
| Minimal install | ✅ Yes | ❌ Bloated | ⚠️ Moderate |
| AUR packages | ✅ 80,000+ | ❌ No | ❌ No |
| Customizability | ✅ Full | ❌ Limited | ⚠️ Moderate |
| Learning curve | ⚠️ Steep | ✅ Easy | ✅ Easy |

## Why KDE Plasma 6?

| Feature | KDE Plasma 6 | GNOME | Hyprland |
|---------|--------------|-------|----------|
| Customization | ✅ Extreme | ⚠️ Limited | ✅ Extreme |
| Memory usage | ⚠️ 800MB | ❌ 1.2GB | ✅ 200MB |
| Wayland support | ✅ Native | ✅ Native | ✅ Native |
| macOS-like look | ✅ Easy | ⚠️ Hard | ✅ Possible |
| Learning curve | ✅ Easy | ✅ Easy | ❌ Hard |
| Features | ✅ Many | ⚠️ Few | ⚠️ Few |

## Hardware Support

Lithos is optimized for modern hardware:

- **CPU**: AMD Ryzen, Intel Core (latest gen)
- **GPU**: NVIDIA RTX, AMD Radeon, Intel Arc
- **RAM**: DDR4/DDR5 support
- **Storage**: NVMe, SSD, HDD
- **WiFi**: Latest Intel/Realtek chipsets
- **Bluetooth**: Full support

## Roadmap

### Phase 1: MVP (Current)
- [x] Basic archiso profile
- [x] Package lists
- [x] Boot configuration
- [x] lithpkg CLI tool
- [ ] Build and test ISO
- [ ] Cyberpunk theming

### Phase 2: Polish
- [ ] Custom SDDM theme
- [ ] Plymouth boot animation
- [ ] Default applications
- [ ] Documentation

### Phase 3: Advanced Features
- [ ] Custom pacman repository
- [ ] Transaction support
- [ ] Multiple flavours
- [ ] Mobile support

## Contributing

1. Fork the repository
2. Create a feature branch
3. Commit your changes
4. Push to the branch
5. Create a Pull Request

## License

This project is licensed under the GPL v3 - see the LICENSE file for details.

## Acknowledgments

- Arch Linux for the base system
- KDE Community for Plasma 6
- The Linux community for inspiration
