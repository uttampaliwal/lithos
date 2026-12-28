#!/usr/bin/env bash
# Lithos live environment customization
# Runs inside the freshly installed airootfs during the ISO build.

set -euo pipefail

# ---------------------------------------------------------------------------
# Identity and locale
# ---------------------------------------------------------------------------
printf 'lithos\n' > /etc/hostname
cat > /etc/hosts <<'EOF'
127.0.0.1 localhost
::1 localhost
127.0.1.1 lithos.localdomain lithos
EOF

# Keep /etc/os-release as a symlink to /usr/lib/os-release and seed the live
# identity from the installed lithos-branding package. mkarchiso already
# appended the live-only IMAGE_ID and IMAGE_VERSION to /usr/lib/os-release, so
# capture and restore those lines while replacing the base file.
if [[ ! -r /usr/share/lithos/os-release ]]; then
    echo "ERROR: lithos-branding package did not install /usr/share/lithos/os-release" >&2
    exit 1
fi
if [[ ! -r /usr/lib/os-release ]]; then
    echo "ERROR: /usr/lib/os-release is missing before live identity setup" >&2
    exit 1
fi
image_id=$(sed -n 's/^IMAGE_ID=//p' /usr/lib/os-release)
image_version=$(sed -n 's/^IMAGE_VERSION=//p' /usr/lib/os-release)
if [[ -z "$image_id" || -z "$image_version" ]]; then
    echo "ERROR: mkarchiso did not seed IMAGE_ID/IMAGE_VERSION in /usr/lib/os-release" >&2
    exit 1
fi
rm -f /etc/os-release
install -m 0644 /usr/share/lithos/os-release /usr/lib/os-release
printf 'IMAGE_ID=%s\nIMAGE_VERSION=%s\n' "$image_id" "$image_version" >> /usr/lib/os-release
ln -s ../usr/lib/os-release /etc/os-release

cat > /etc/locale.conf <<'EOF'
LANG=en_US.UTF-8
EOF
cat > /etc/vconsole.conf <<'EOF'
KEYMAP=us
EOF
ln -sf /usr/share/zoneinfo/UTC /etc/localtime
hwclock --systohc --utc 2>/dev/null || true

if [[ -f /etc/locale.gen ]]; then
    sed -i 's/^#en_US\.UTF-8/en_US.UTF-8/' /etc/locale.gen
    locale-gen
fi

# The live pacman.conf is kept in /usr/share/lithos/config so pacstrap's
# pacman package cannot overwrite it before this script runs. It enables the
# signed [lithos] repository through /etc/pacman.d/lithos-mirrorlist installed
# by the lithos-mirrorlist package.
install -m 0644 /usr/share/lithos/config/pacman.conf /etc/pacman.conf

# ---------------------------------------------------------------------------
# Boot splash and initramfs
# ---------------------------------------------------------------------------
# Restore the Lithos Plymouth theme configuration after package installation,
# then rebuild the initramfs so the selected theme is embedded.
install -d -m 0755 /etc/plymouth
cat > /etc/plymouth/plymouthd.conf <<'EOF'
# Lithos Plymouth daemon configuration
[Daemon]
Theme=lithos
ShowDelay=0
DeviceTimeout=8
EOF
chmod 0644 /etc/plymouth/plymouthd.conf
rm -f /etc/plymouth/plymouthd.conf.pacnew

mkinitcpio -P

# ---------------------------------------------------------------------------
# Live user, groups, and dotfiles
# ---------------------------------------------------------------------------
# Deploy shared skel files installed by the lithos-skel package so useradd and
# future users get the Lithos defaults.
install -d -m 0755 /etc/skel
cp -a /usr/share/lithos/skel/. /etc/skel/

for group in wheel audio video input storage optical network rfkill kvm render; do
    groupadd -f "$group"
done

if ! id lithos >/dev/null 2>&1; then
    useradd -m -u 1000 -s /bin/bash \
        -G wheel,audio,video,input,storage,optical,network,rfkill,kvm,render \
        lithos
fi

# Live ISO credentials are documented in README.md.
printf 'lithos:lithos\n' | chpasswd
printf 'root:lithos\n' | chpasswd
chmod 0600 /etc/shadow /etc/gshadow

# Ensure the live user owns its home and has the custom dotfiles
cp -a /usr/share/lithos/skel/. /home/lithos/
chown -R lithos:lithos /home/lithos
chmod 0755 /home/lithos

# ---------------------------------------------------------------------------
# Services
# ---------------------------------------------------------------------------
install -d -m 0755 /etc/systemd/system/multi-user.target.wants
install -d -m 0700 /etc/pacman.d/gnupg

systemctl set-default graphical.target
for unit in \
    sddm.service \
    NetworkManager.service \
    bluetooth.service \
    power-profiles-daemon.service \
    systemd-resolved.service \
    systemd-timesyncd.service \
    pacman-init.service; do
    systemctl enable "$unit"
done

# Remove the build-time mirrorlist hook (the live mirrorlist is already prepared)
rm -f /etc/pacman.d/hooks/uncomment-mirrors.hook

# ---------------------------------------------------------------------------
# Flatpak remote (best effort; requires network during the build)
# ---------------------------------------------------------------------------
if command -v flatpak >/dev/null 2>&1; then
    flatpak remote-add --system --if-not-exists flathub \
        https://dl.flathub.org/repo/flathub.flatpakrepo || \
        echo "Warning: could not add the Flathub remote (run 'flatpak remote-add --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo' after boot)" >&2
fi
