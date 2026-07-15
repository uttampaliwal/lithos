#!/bin/bash
# Lithos Quick Setup Script
# This script sets up the Lithos build environment on Arch Linux

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}╔══════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║                    Lithos Setup Script                       ║${NC}"
echo -e "${BLUE}║        A Futuristic Linux Distribution Builder               ║${NC}"
echo -e "${BLUE}╚══════════════════════════════════════════════════════════════╝${NC}"
echo ""

# Check if running as root
if [ "$EUID" -eq 0 ]; then
    echo -e "${RED}Please do not run this script as root${NC}"
    exit 1
fi

# Check if on Arch Linux
if ! grep -q -E "Arch|Manjaro" /etc/os-release 2>/dev/null; then
    echo -e "${RED}This script is designed for Arch Linux or Manjaro${NC}"
    echo -e "${YELLOW}For other distros, install archiso manually${NC}"
    exit 1
fi

# Install dependencies
echo -e "${GREEN}[1/5] Installing build dependencies...${NC}"
sudo pacman -S --needed --noconfirm \
    archiso \
    cpio \
    gzip \
    xorriso \
    mtools \
    fdisk \
    grub \
    efibootmgr \
    squashfs-tools \
    qemu-full \
    edk2-ovmf \
    git \
    make

echo -e "${GREEN}[2/5] Installing package manager dependencies...${NC}"
sudo pacman -S --needed --noconfirm \
    python \
    python-pip \
    flatpak \
    base-devel

echo -e "${GREEN}[3/5] Setting up Flatpak...${NC}"
flatpak remote-add --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo

echo -e "${GREEN}[4/5] Installing lithpkg...${NC}"
sudo cp tools/lithpkg/lithpkg.py /usr/local/bin/lithpkg
sudo chmod +x /usr/local/bin/lithpkg

echo -e "${GREEN}[5/5] Updating mirrorlist...${NC}"
if command -v reflector &> /dev/null; then
    sudo reflector --latest 10 --protocol https --sort rate --save /etc/pacman.d/mirrorlist
else
    echo -e "${YELLOW}Reflector not installed, skipping mirrorlist update${NC}"
fi

echo ""
echo -e "${BLUE}╔══════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║                    Setup Complete!                           ║${NC}"
echo -e "${BLUE}╚══════════════════════════════════════════════════════════════╝${NC}"
echo ""
echo -e "${GREEN}Next steps:${NC}"
echo -e "  1. Build the ISO:    ${YELLOW}make build${NC}"
echo -e "  2. Test in QEMU:     ${YELLOW}make test${NC}"
echo -e "  3. Use package mgr:  ${YELLOW}lithpkg --help${NC}"
echo ""
echo -e "${GREEN}Build time: 30-60 minutes depending on your system${NC}"
echo -e "${GREEN}Output will be: out/lithos-*.iso${NC}"
echo ""
