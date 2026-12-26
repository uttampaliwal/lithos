#!/usr/bin/env bash
# shellcheck disable=SC2034
# Lithos - A Futuristic Linux Distribution
# Profile definition for archiso

# ISO metadata
iso_name="lithos"
iso_label="LITHOS_1_0"
iso_publisher="Lithos Project <https://github.com/uttampaliwal/lithos>"
iso_application="Lithos - A Futuristic Linux Distribution"
iso_version="1.0.0"
install_dir="lithos"

# Kernel command line appended to every boot entry.
# cow_spacesize=50% gives the live writable overlay up to half of RAM instead
# of the archiso default of only 256 MiB.
# Override at build time for debugging (for example
# LITHOS_KERNEL_PARAMS="quiet splash cow_spacesize=50% console=ttyS0").
kernel_params_x86_64="${LITHOS_KERNEL_PARAMS:-quiet splash cow_spacesize=50%}"

# Package variant: minimal (default) or full
# Select with `LITHOS_VARIANT=full mkarchiso ...` or `make build VARIANT=full`.
case "${LITHOS_VARIANT:-minimal}" in
    minimal) packages="packages.x86_64.minimal" ;;
    full)    packages="packages.x86_64" ;;
    *)
        echo "Unknown LITHOS_VARIANT '${LITHOS_VARIANT}'. Use 'minimal' or 'full'." >&2
        exit 1
        ;;
esac

# Boot modes (BIOS + UEFI)
bootmodes=(
    'bios.syslinux'
    'uefi.grub'
)

# Build modes
buildmodes=('iso')

# Target architecture
arch='x86_64'

# Package manager configuration (core, extra, multilib)
pacman_conf='pacman.conf'

# Filesystem image type
airootfs_image_type='squashfs'

# Compression options (zstd for speed + good compression)
airootfs_image_tool_options=('-comp' 'zstd' '-Xcompression-level' '19')

# File permissions (sensitive files)
file_permissions=(
    ["/etc/sudoers.d"]="0:0:755"
    ["/etc/sudoers.d/lithos"]="0:0:440"
    ["/etc/mkinitcpio.conf.d"]="0:0:755"
    ["/etc/mkinitcpio.conf.d/archiso.conf"]="0:0:644"
    ["/etc/plymouth/plymouthd.conf"]="0:0:644"
    ["/etc/sddm.conf"]="0:0:644"
    ["/etc/pacman.d/mirrorlist"]="0:0:644"
    ["/root"]="0:0:700"
    ["/root/customize_airootfs.sh"]="0:0:755"
    ["/usr/local/bin/lithpkg"]="0:0:755"
    ["/usr/local/bin/lithos-install"]="0:0:755"
)
