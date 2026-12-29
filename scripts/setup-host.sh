#!/usr/bin/env bash
# Lithos build environment setup for Arch Linux.
#
# Installs the host packages needed to build and test the Lithos ISO.
# This script does NOT install lithpkg onto the host, modify the host
# mirrorlist, or configure host Flatpak remotes.

set -euo pipefail

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

if [[ ${EUID} -eq 0 ]]; then
    echo -e "${RED}Do not run this script as root. Run it as your normal user; sudo is used only for pacman.${NC}" >&2
    exit 1
fi

if [[ ! -r /etc/os-release ]] || ! grep -qE '^(ID=arch|ID_LIKE=.*arch)' /etc/os-release; then
    echo -e "${RED}This script is intended for Arch Linux (or an Arch-based system with Arch repositories).${NC}" >&2
    exit 1
fi

if ! command -v sudo >/dev/null 2>&1; then
    echo -e "${RED}sudo is required to install build dependencies.${NC}" >&2
    exit 1
fi

echo -e "${BLUE}Lithos build environment setup${NC}"
echo ""

# Host packages:
#   archiso, arch-install-scripts, ... - ISO build tools
#   libisoburn / mtools / dosfstools / squashfs-tools - ISO and filesystem images
#   grub - UEFI GRUB image and config syntax tools
#   qemu-desktop + edk2-ovmf - BIOS and UEFI test VMs
#   make, git, python - build automation, source control, lithpkg/checks
#   base-devel, devtools - clean-chroot PKGBUILD builds (extra-x86_64-build)
#   namcap, shellcheck, python-pytest - optional package/lint/unit checks
#   python-yaml - installer YAML validation and unit tests
HOST_PACKAGES=(
    archiso
    arch-install-scripts
    archlinux-keyring
    gnupg
    base-devel
    devtools
    namcap
    shellcheck
    python-pytest
    python-yaml
    cpio
    gzip
    zstd
    squashfs-tools
    libisoburn
    mtools
    dosfstools
    e2fsprogs
    grub
    efibootmgr
    qemu-desktop
    edk2-ovmf
    make
    git
    python
)

echo -e "${GREEN}[1/3] Installing build dependencies with pacman...${NC}"
sudo pacman -S --needed --noconfirm "${HOST_PACKAGES[@]}"

echo -e "${GREEN}[2/3] Verifying required commands...${NC}"
missing=()
for cmd in mkarchiso pacstrap arch-chroot xorriso mksquashfs mkfs.fat mmd mcopy \
           bsdtar grub-mkstandalone grub-script-check python3 make unshare \
           pacman-key gpg gpgconf qemu-system-x86_64 makepkg repo-add \
           extra-x86_64-build namcap shellcheck pytest; do
    if ! command -v "${cmd}" >/dev/null 2>&1; then
        missing+=("${cmd}")
    fi
done
if (( ${#missing[@]} > 0 )); then
    echo -e "${RED}Missing commands after installation: ${missing[*]}${NC}" >&2
    exit 1
fi

if ! python3 -c 'import yaml' >/dev/null 2>&1; then
    echo -e "${RED}Python PyYAML module is required for installer YAML validation (python-yaml).${NC}" >&2
    exit 1
fi

if [[ ! -r /usr/share/edk2/x64/OVMF_CODE.4m.fd || ! -r /usr/share/edk2/x64/OVMF_VARS.4m.fd ]]; then
    echo -e "${YELLOW}Warning: OVMF 4 MiB firmware files were not found under /usr/share/edk2/x64/.${NC}" >&2
    echo -e "${YELLOW}UEFI testing may need OVMF_CODE/OVMF_VARS overrides in the Makefile.${NC}" >&2
fi

if [[ ! -w /dev/kvm ]]; then
    echo -e "${YELLOW}Note: /dev/kvm is not writable; QEMU tests will fall back to software emulation (slow).${NC}"
fi

echo -e "${GREEN}[3/3] Environment ready.${NC}"
echo ""
echo "This script did not change your host mirrorlist, Flatpak remotes, or /usr/local/bin."
echo ""
echo -e "${BLUE}Next steps:${NC}"
echo "  1. Review and run static checks:  ${YELLOW}make check${NC}"
echo "  2. Build the minimal live ISO:    ${YELLOW}make build VARIANT=minimal${NC}"
echo "  3. Inspect the output:            ${YELLOW}make iso-info${NC}"
echo "  4. Test BIOS boot in QEMU:        ${YELLOW}make test-bios${NC}"
echo "  5. Test UEFI boot in QEMU:        ${YELLOW}make test-efi${NC}"
echo "  6. Build local packages (no sudo): ${YELLOW}make repo-build REPO_ARGS=--local${NC}"
echo "     Clean-chroot package build:    ${YELLOW}make repo-build${NC} (uses sudo + devtools)"
echo ""
echo "Default work directory: /var/tmp/lithos-work (must not be tmpfs)"
echo "Default output:         out/lithos-0.2.0-x86_64.iso"
echo "Live login:             lithos / lithos  (root password: lithos)"
echo "Documentation:          README.md and docs/"
