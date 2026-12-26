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

# Keep /etc/os-release as a symlink to /usr/lib/os-release (mkarchiso appends
# IMAGE_ID and IMAGE_VERSION to /usr/lib/os-release during the ISO build).
rm -f /etc/os-release
cat > /usr/lib/os-release <<'EOF'
NAME="Lithos"
PRETTY_NAME="Lithos Linux 1.0.0"
ID=lithos
ID_LIKE=arch
BUILD_ID=rolling
ANSI_COLOR="38;2;0;217;255"
HOME_URL="https://github.com/uttampaliwal/lithos"
DOCUMENTATION_URL="https://github.com/uttampaliwal/lithos/blob/master/README.md"
SUPPORT_URL="https://github.com/uttampaliwal/lithos/issues"
BUG_REPORT_URL="https://github.com/uttampaliwal/lithos/issues"
LOGO=lithos
IMAGE_ID=lithos
IMAGE_VERSION=1.0.0
EOF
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

# The profile pacman.conf is kept in /usr/share/lithos/config so pacstrap's
# pacman package cannot overwrite it before this script runs.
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
# Deploy shared skel files so useradd and future users get the Lithos defaults.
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
