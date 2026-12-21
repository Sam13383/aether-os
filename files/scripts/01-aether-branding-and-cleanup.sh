#!/usr/bin/env bash
# Aether OS v6 – Build-time Standalone Rebranding, Bazzite/Steam Autostart Removal, SDDM Guard, Plymouth & Caches
set -euo pipefail

echo "=== [Aether OS v6] 1. Rebranding os-release & hostname ==="
if [[ -f /usr/lib/os-release ]]; then
  VERSION_ID_VAL="$(grep -E "^VERSION_ID=" /usr/lib/os-release | head -n1 | cut -d= -f2- || echo 43)"
  PLATFORM_ID_VAL="$(grep -E "^PLATFORM_ID=" /usr/lib/os-release | head -n1 | cut -d= -f2- || echo "\"platform:f43\"")"
  OSTREE_VER_VAL="$(grep -E "^OSTREE_VERSION=" /usr/lib/os-release | head -n1 | cut -d= -f2- || true)"

  cat > /usr/lib/os-release <<EOF
NAME="Aether OS"
VERSION="6.0 (Matte Glass)"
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

echo "=== [Aether OS v6] 2. Removing & Masking Bazzite Portal, Yafti & Steam Autostart ==="
for autostart_dir in /etc/xdg/autostart /usr/etc/xdg/autostart /usr/share/autostart; do
  if [[ -d "$autostart_dir" ]]; then
    rm -f "$autostart_dir/"*bazzite* "$autostart_dir/"*yafti* "$autostart_dir/"*ublue* "$autostart_dir/"*firstboot* "$autostart_dir/"*portal* "$autostart_dir/"*announcement* "$autostart_dir/"*steam* 2>/dev/null || true
  fi
done

mkdir -p /etc/xdg/autostart
for masked in bazzite-portal.desktop yafti.desktop steam.desktop; do
  cat > "/etc/xdg/autostart/$masked" <<EOF
[Desktop Entry]
Type=Application
Name=Disabled
Hidden=true
NoDisplay=true
EOF
done

rm -f /usr/share/applications/*bazzite* /usr/share/applications/*yafti* /usr/share/applications/*ublue-portal* /usr/share/applications/*discourse* /etc/profile.d/*bazzite* /etc/profile.d/*ublue-motd* /etc/profile.d/*motd* 2>/dev/null || true

for unit_dir in /usr/lib/systemd/user /usr/lib/systemd/system /etc/systemd/user /etc/systemd/system; do
  if [[ -d "$unit_dir" ]]; then
    find "$unit_dir" -maxdepth 2 \( -iname "*bazzite-portal*" -o -iname "*bazzite-announcement*" -o -iname "*ublue-announcement*" -o -iname "*ublue-motd*" -o -iname "*yafti*" -o -iname "*bazzite-firstboot*" -o -iname "*steam-autostart*" -o -iname "*bazzite-steam*" \) -delete 2>/dev/null || true
  fi
done

echo "=== [Aether OS v6] 3. Enforcing aether-matte SDDM Theme ==="
rm -f /etc/sddm.conf.d/*bazzite* /usr/lib/sddm/sddm.conf.d/*bazzite* 2>/dev/null || true
for cfg in /etc/sddm.conf /etc/sddm.conf.d/*.conf /usr/lib/sddm/sddm.conf.d/*.conf; do
  if [[ -f "$cfg" && "$(basename "$cfg")" != "zzz-aether.conf" && "$(basename "$cfg")" != "99-aether.conf" ]]; then
    sed -i -E 's/^[[:space:]]*Current[[:space:]]*=/# Disabled by Aether OS: Current=/g' "$cfg" || true
  fi
done

echo "=== [Aether OS v6] 4. Permissions, Services & Plymouth ==="
chmod 755 /usr/bin/aether-* /usr/libexec/aether-* 2>/dev/null || true

mkdir -p /etc/systemd/user/default.target.wants /etc/systemd/system/graphical.target.wants
ln -sf /etc/systemd/user/aether-agent-daemon.service /etc/systemd/user/default.target.wants/aether-agent-daemon.service
ln -sf /etc/systemd/user/aether-store.service /etc/systemd/user/default.target.wants/aether-store.service
ln -sf /etc/systemd/user/aether-settings.service /etc/systemd/user/default.target.wants/aether-settings.service
ln -sf /usr/lib/systemd/system/aether-sddm-fix.service /etc/systemd/system/graphical.target.wants/aether-sddm-fix.service

if command -v plymouth-set-default-theme >/dev/null 2>&1; then
  plymouth-set-default-theme aether-boot || true
fi

echo "=== [Aether OS v6] 5. Native Wayland for Brave & Icon/Desktop Caches ==="
if [[ -f /usr/share/applications/brave-browser.desktop ]]; then
  if ! grep -q "ozone-platform-hint=auto" /usr/share/applications/brave-browser.desktop; then
    sed -i -E 's|^(Exec=/usr/bin/brave-browser[^[:space:]]*)|\1 --ozone-platform-hint=auto --enable-features=WaylandWindowDecorations|g' /usr/share/applications/brave-browser.desktop || true
  fi
fi

if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -f -t /usr/share/icons/AetherIcons || true
  gtk-update-icon-cache -f -t /usr/share/icons/hicolor || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database /usr/share/applications || true
fi
echo "=== [Aether OS v6] Build setup complete ==="
