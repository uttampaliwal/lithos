#!/usr/bin/env bash
# Lithos - A Futuristic Linux Distribution
# Profile definition for archiso

# ISO metadata
iso_name="lithos"
iso_label="LITHOS_$(date +%Y%m)"
iso_publisher="Lithos Project <https://lithos.org>"
iso_application="Lithos - A Futuristic Linux Distribution"
iso_version="1.0.0"
install_dir="lithos"

# Boot modes (BIOS + UEFI)
bootmodes=(
    'bios.syslinux.mbr'
    'uefi-x64.grub.esp'
    'uefi-x64.systemd-boot.esp'
)

# Build modes
buildmodes=('iso')

# Target architecture
arch='x86_64'

# Package manager configuration
pacman_conf='pacman.conf'

# Filesystem image type
airootfs_image_type='squashfs'

# Compression options (zstd for speed + good compression)
airootfs_image_tool_options=('-comp' 'zstd' '-Xcompression-level' '19')

# File permissions (sensitive files)
file_permissions=(
    ['/etc/shadow']='0:0:0600'
    ['/etc/gshadow']='0:0:0600'
    ['/etc/sudoers.d']='0:0:0750'
    ['/root']='0:0:0750'
)
