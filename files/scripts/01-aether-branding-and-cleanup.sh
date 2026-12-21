#!/usr/bin/env bash
# Aether OS – Build-time Standalone Rebranding, Bazzite Cleanup, SDDM Override Fix, Steam Autostart Mask, Plymouth & Cache Setup
set -euo pipefail

echo "=== [Aether OS] 1. Rebranding os-release & hostname ==="
if [[ -f /usr/lib/os-release ]]; then
  VERSION_ID_VAL="$(grep -E "^VERSION_ID=" /usr/lib/os-release | head -n1 | cut -d= -f2- || echo 43)"
  PLATFORM_ID_VAL="$(grep -E "^PLATFORM_ID=" /usr/lib/os-release | head -n1 | cut -d= -f2- || echo "\"platform:f43\"")"
  OSTREE_VER_VAL="$(grep -E "^OSTREE_VERSION=" /usr/lib/os-release | head -n1 | cut -d= -f2- || true)"

  cat > /usr/lib/os-release <<EOF
NAME="Aether OS"
VERSION="1.0 (Matte Glass)"
ID=aether-os
ID_LIKE="fedora"
VERSION_ID=$VERSION_ID_VAL
PLATFORM_ID=$PLATFORM_ID_VAL
PRETTY_NAME="Aether OS"
ANSI_COLOR="0;36"
LOGO="aether-os"
CPE_NAME="cpe:/o:aether-os:aether:$VERSION_ID_VAL"
DEFAULT_HOSTNAME="aether"
HOME_URL="https://github.com/Sam13383/aether-os"
DOCUMENTATION_URL="https://github.com/Sam13383/aether-os"
SUPPORT_URL="https://github.com/Sam13383/aether-os/issues"
BUG_REPORT_URL="https://github.com/Sam13383/aether-os/issues"
VENDOR_NAME="Aether"
VARIANT="Desktop"
VARIANT_ID=aether-desktop
EOF
  if [[ -n "$OSTREE_VER_VAL" ]]; then
    echo "OSTREE_VERSION=$OSTREE_VER_VAL" >> /usr/lib/os-release
  fi
  ln -sf ../usr/lib/os-release /etc/os-release
fi

echo "aether" > /etc/hostname

echo "=== [Aether OS] 2. Removing Bazzite Portal, Announcements, Firstboot & Unsolicited Steam Autostart ==="
rm -f \
  /etc/xdg/autostart/*bazzite* \
  /etc/xdg/autostart/*yafti* \
  /etc/xdg/autostart/*ublue* \
  /etc/xdg/autostart/*firstboot* \
  /etc/xdg/autostart/*portal* \
  /etc/xdg/autostart/*announcement* \
  /etc/xdg/autostart/*steam* \
  /usr/share/autostart/*steam* \
  /usr/share/applications/*bazzite* \
  /usr/share/applications/*yafti* \
  /usr/share/applications/*ublue-portal* \
  /usr/share/applications/*discourse* \
  /etc/profile.d/*bazzite* \
  /etc/profile.d/*ublue-motd* \
  /etc/profile.d/*motd* \
  2>/dev/null || true

for unit_dir in /usr/lib/systemd/user /usr/lib/systemd/system /etc/systemd/user /etc/systemd/system; do
  if [[ -d "$unit_dir" ]]; then
    find "$unit_dir" -maxdepth 2 \( \
      -iname "*bazzite-portal*" -o \
      -iname "*bazzite-announcement*" -o \
      -iname "*ublue-announcement*" -o \
      -iname "*ublue-motd*" -o \
      -iname "*yafti*" -o \
      -iname "*bazzite-firstboot*" -o \
      -iname "*steam-autostart*" -o \
      -iname "*bazzite-steam*" \
    \) -delete 2>/dev/null || true
  fi
done

echo "=== [Aether OS] 3. Enforcing Aether SDDM Theme (removing all competing Current= entries) ==="
rm -f /etc/sddm.conf.d/*bazzite* /usr/lib/sddm/sddm.conf.d/*bazzite* 2>/dev/null || true
for cfg in /etc/sddm.conf /etc/sddm.conf.d/*.conf /usr/lib/sddm/sddm.conf.d/*.conf; do
  if [[ -f "$cfg" && "$(basename "$cfg")" != "zzz-aether.conf" ]]; then
    sed -i -E 's/^[[:space:]]*Current[[:space:]]*=/# Disabled by Aether OS: Current=/g' "$cfg" || true
  fi
done

echo "=== [Aether OS] 4. Permissions, Daemon Enable & Plymouth Startup Animation ==="
chmod 755 /usr/bin/aether-* /usr/libexec/aether-* 2>/dev/null || true

mkdir -p /etc/systemd/user/default.target.wants
ln -sf /etc/systemd/user/aether-agent-daemon.service /etc/systemd/user/default.target.wants/aether-agent-daemon.service

if command -v plymouth-set-default-theme >/dev/null 2>&1; then
  plymouth-set-default-theme aether-boot || true
fi

echo "=== [Aether OS] 4b. Enabling Native Wayland Rendering for Brave Browser ==="
if [[ -f /usr/share/applications/brave-browser.desktop ]]; then
  if ! grep -q "ozone-platform-hint=auto" /usr/share/applications/brave-browser.desktop; then
    sed -i -E 's|^(Exec=/usr/bin/brave-browser[^[:space:]]*)|\1 --ozone-platform-hint=auto --enable-features=WaylandWindowDecorations|g' /usr/share/applications/brave-browser.desktop || true
  fi
fi

echo "=== [Aether OS] 5. Updating Icon & Desktop Caches ==="
update-desktop-database /usr/share/applications 2>/dev/null || true
gtk-update-icon-cache -f /usr/share/icons/hicolor 2>/dev/null || true
gtk-update-icon-cache -f /usr/share/icons/AetherIcons 2>/dev/null || true
fc-cache -f 2>/dev/null || true

echo "=== [Aether OS] Branding & cleanup complete! ==="
