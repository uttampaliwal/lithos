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

## Development Setup

### System Requirements

#### For Building the ISO
- **OS**: Arch Linux (required for archiso)
- **Disk**: 20GB+ free space (10GB for build chroot, 10GB for output)
- **RAM**: 4GB minimum (8GB recommended)
- **CPU**: Any modern x86_64 processor
- **Internet**: Required for package downloads

#### For Running the Installed System
| Variant | Disk | RAM | GPU |
|---------|------|-----|-----|
| **Minimal** | **5-8GB** | **1-2GB idle** | Integrated only |
| Full | 10-15GB | 2-4GB idle | Any |

**The 20GB is only for building.** The installed system is 5-15GB compressed.

### Step-by-Step Setup

#### 1. Clone the Repository

```bash
git clone https://github.com/yourusername/lithos.git
cd lithos
```

#### 2. Install Build Dependencies

```bash
sudo pacman -S --needed --noconfirm \
    archiso \
    cpio \
    gzip \
    xorriso \
    mtools \
    fdisk \
    grub \
    efibootmgr \
    memtest86+ \
    squashfs-tools \
    git \
    make
```

Or use the setup script:
```bash
./setup.sh
```

#### 3. Configure Your Build Environment

**IMPORTANT**: Do NOT use `/tmp` for the work directory. On most Arch-based systems, `/tmp` is a RAM-based filesystem (tmpfs) with limited space. Use your home directory instead.

```bash
# Check if /tmp is tmpfs
df -Th /tmp

# If it shows "tmpfs", use your home directory:
WORK_DIR=~/lithos-work

# Otherwise (if /tmp is on disk), you can use:
WORK_DIR=/tmp/lithos-work
```

#### 4. Choose Package Variant

| Variant | Packages | Installed Size | Best For |
|---------|----------|----------------|----------|
| **Minimal** (`packages.x86_64.minimal`) | ~100 | 5-8GB | 256GB/8GB/no-dGPU systems |
| Full (`packages.x86_64`) | ~170 | 10-15GB | Full-featured desktop |

```bash
# For limited hardware, use minimal:
cp packages.x86_64.minimal packages.x86_64
```

#### 5. Build the ISO

```bash
# Clean previous builds (if any)
rm -rf ~/lithos-work

# Build ISO (use home directory for work)
sudo mkarchiso -v -w ~/lithos-work -o ~/dev/lithos/out .
```

**Build time**: 30-60 minutes depending on internet speed and hardware.

**Output**: `~/dev/lithos/out/lithos-1.0.0-x86_64.iso`

#### 5. Test the ISO

```bash
# Test in QEMU/KVM (recommended)
make test

# Or manually
qemu-system-x86_64 \
    -m 8192 \
    -smp 8 \
    -cpu host \
    -enable-kvm \
    -drive file=out/lithos-1.0.0-x86_64.iso,media=cdrom,if=ide \
    -boot d \
    -net nic,model=virtio \
    -net user \
    -vga virtio \
    -display gtk
```

### What's Removed in Minimal

| Removed | Why | Install Later |
|---------|-----|---------------|
| NVIDIA drivers | No dGPU | Not needed |
| Docker | Heavy, ~500MB | `sudo pacman -S docker` |
| Development tools | User-specific | `sudo pacman -S base-devel git` |
| X11 fallback | Wayland works | `sudo pacman -S xorg-server` |
| lib32 packages | No 32-bit apps | `sudo pacman -S lib32-mesa` |
| Duplicate KDE apps | bloat | Use Flatpak |
| Extra fonts | Space | `sudo pacman -S noto-fonts` |
| nmap, bind | Networking | `sudo pacman -S nmap bind` |

**Tip**: Install desktop apps via Flatpak instead of pacman:
```bash
flatpak install flathub org.mozilla.firefox
flatpak install flathub com.visualstudio.code
flatpak install flathub org.libreoffice.LibreOffice
```

#### 6. Create Bootable USB

```bash
# List USB devices
lsblk

# Write ISO to USB (DANGEROUS - will destroy data)
sudo dd if=out/lithos-1.0.0-x86_64.iso of=/dev/sdX bs=4M status=progress oflag=sync
```

Replace `/dev/sdX` with your actual USB device.

### Troubleshooting

#### "no usable package repositories configured"
- Ensure you have internet connection
- Check if `/etc/pacman.d/mirrorlist` has active mirrors
- Try `sudo pacman -Sy` to sync databases

#### "error: target not found: <package>"
- Check package name: `pacman -Ss <package>`
- Some packages may be in AUR (not supported by archiso)
- Remove the package from `packages.x86_64`

#### "Write failed" or "No space left"
- Do NOT use `/tmp` for work directory (it's often RAM-based)
- Use `~/lithos-work` instead
- Check disk space: `df -h`

#### Build fails with permission errors
- Run with `sudo`
- Ensure you're in the project directory

### Customization

#### Add/Remove Packages

Edit `packages.x86_64`:
```bash
# Add a package
echo "package-name" >> packages.x86_64

# Remove a package
sed -i '/package-name/d' packages.x86_64
```

#### Change Theming

- **Colors**: Edit `airootfs/etc/skel/.local/share/color-schemes/LithosCyberpunk.colors`
- **Terminal**: Edit `airootfs/etc/skel/.config/alacritty/alacritty.toml`
- **Login Screen**: Edit `airootfs/usr/share/sddm/themes/lithos/theme.conf`
- **Boot Animation**: Edit `airootfs/usr/share/plymouth/themes/lithos/`

#### Change ISO Metadata

Edit `profiledef.sh`:
```bash
iso_name="lithos"
iso_label="LITHOS_$(date +%Y%m)"
iso_publisher="Your Name <your@email.com>"
iso_application="Lithos - Your Custom Distribution"
```

## Project Structure

```
lithos/
├── profiledef.sh          # ISO metadata and build settings
├── pacman.conf            # Package manager configuration
├── packages.x86_64        # List of packages to install
├── airootfs/              # Live filesystem overlay
│   ├── etc/
│   │   ├── pacman.conf    # Live environment pacman config
│   │   ├── sddm.conf      # Display manager config
│   │   ├── sudoers.d/     # Sudo rules
│   │   └── skel/          # Default user dotfiles
│   │       ├── .bashrc    # Shell configuration
│   │       └── .config/   # App configs (Alacritty, Kitty, Neovim)
│   └── usr/share/
│       ├── sddm/themes/   # Login screen theme
│       └── plymouth/      # Boot animation
├── grub/                  # GRUB boot menu theme
├── syslinux/              # BIOS boot config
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

## Use Package Manager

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
- [x] Boot configuration (BIOS + UEFI)
- [x] lithpkg CLI tool
- [x] Cyberpunk theming
- [ ] Build and test ISO
- [ ] Custom SDDM theme
- [ ] Plymouth boot animation

### Phase 2: Polish
- [ ] Default applications
- [ ] Custom GRUB theme
- [ ] Plymouth boot animation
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
