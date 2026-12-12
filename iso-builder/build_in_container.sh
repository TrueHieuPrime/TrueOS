#!/usr/bin/env bash
set -euo pipefail

export DEBIAN_FRONTEND=noninteractive

WORK_DIR="${WORK_DIR:-/work}"
PREBUILT_DIR="$WORK_DIR/iso-builder/prebuilt"
OUT_DIR="$WORK_DIR/iso-builder/out"
CFG_DIR="$WORK_DIR/desktop-winlike/configs"
LB_DIR="/tmp/eduos-lb"

echo "=== [1/6] Checking prebuilt EduOS Rust binaries ==="
test -x "$PREBUILT_DIR/edu-exe-runner" || { echo "Missing edu-exe-runner" >&2; exit 1; }
test -x "$PREBUILT_DIR/focus-guard" || { echo "Missing focus-guard" >&2; exit 1; }

echo "=== [2/6] Installing live-build & theme tools inside Debian Bookworm container ==="
apt-get update
apt-get install -y --no-install-recommends \
    live-build \
    debootstrap \
    squashfs-tools \
    xorriso \
    isolinux \
    syslinux-common \
    grub-pc-bin \
    grub-efi-amd64-bin \
    dosfstools \
    mtools \
    cpio \
    rsync \
    ca-certificates \
    git \
    sassc \
    fonts-dejavu-core \
    python3 \
    python3-pil

echo "=== [3/6] Configuring live-build for EduOS (Debian 12 + Windows 11 Fluent 2 Solid GUI, i3-7100/4GB/HDD) ==="
rm -rf "$LB_DIR"
mkdir -p "$LB_DIR" "$OUT_DIR"
cd "$LB_DIR"

lb config \
    --mode debian \
    --distribution bookworm \
    --architectures amd64 \
    --binary-images iso-hybrid \
    --compression gzip \
    --bootloaders "syslinux,grub-efi" \
    --debian-installer false \
    --archive-areas "main contrib non-free non-free-firmware" \
    --apt-recommends false \
    --apt-indices false \
    --memtest none \
    --bootappend-live "boot=live components live-config.nocomponents=user-setup,lightdm locales=vi_VN.UTF-8 timezone=Asia/Ho_Chi_Minh keyboard-layouts=us hostname=eduos" \
    --iso-application "EduOS" \
    --iso-volume "EDUOS_V1" \
    --iso-publisher "EduOS Team - THPT Xuan Phuong"

mkdir -p \
    config/package-lists \
    config/hooks/live \
    config/includes.chroot/usr/local/bin \
    config/includes.chroot/opt/eduos \
    config/includes.chroot/etc/systemd/system/multi-user.target.wants \
    config/includes.chroot/etc/systemd/journald.conf.d \
    config/includes.chroot/etc/sysctl.d \
    config/includes.chroot/etc/firefox-esr/policies \
    config/includes.chroot/usr/lib/firefox-esr/distribution \
    config/includes.chroot/etc/xdg/autostart \
    config/includes.chroot/usr/share/applications \
    config/includes.chroot/usr/share/backgrounds \
    config/includes.chroot/usr/share/pixmaps \
    config/includes.chroot/usr/share/themes \
    config/includes.chroot/etc/skel/Desktop \
    config/includes.chroot/etc/skel/.config/gtk-3.0 \
    config/includes.chroot/etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml \
    config/includes.chroot/etc/skel/.config/xfce4/panel/launcher-2 \
    config/includes.chroot/etc/skel/.config/xfce4/panel/launcher-3 \
    config/includes.chroot/etc/skel/.config/xfce4/panel/launcher-4 \
    config/includes.chroot/etc/skel/.config/xfce4/panel/launcher-5 \
    config/includes.chroot/etc/lightdm/lightdm.conf.d

cat > config/package-lists/eduos.list.chroot <<'EOF'
linux-image-amd64
live-boot
live-config
live-config-systemd
systemd-sysv
systemd-zram-generator
network-manager
network-manager-gnome
sudo
user-setup
locales
ca-certificates
curl
wget
unzip
xdg-utils
desktop-file-utils
dbus-x11
x11-xserver-utils
xorg
xserver-xorg-video-vmware
xserver-xorg-video-vesa
xserver-xorg-video-fbdev
xserver-xorg-input-all
lightdm
lightdm-gtk-greeter
xfce4
xfce4-terminal
xfce4-whiskermenu-plugin
xfce4-pulseaudio-plugin
xfce4-notifyd
xfce4-screenshooter
xfce4-appfinder
xfce4-power-manager
xfce4-settings
thunar
mousepad
pulseaudio
pavucontrol
librsvg2-common
gtk2-engines-murrine
gnome-themes-extra
papirus-icon-theme
bibata-cursor-theme
fonts-roboto
fonts-noto-core
fonts-dejavu
fonts-liberation
policykit-1-gnome
firefox-esr
wine
wine64
python3
thonny
ibus
ibus-unikey
EOF

echo "=== [4/6] Generating EduOS Bloom branding & installing Solid Fluent GTK theme (no blur) ==="
python3 "$WORK_DIR/iso-builder/assets/generate_branding.py" --out-dir /tmp/eduos-branding
cp /tmp/eduos-branding/eduos-bloom-light.png config/includes.chroot/usr/share/backgrounds/
cp /tmp/eduos-branding/eduos-bloom-dark.png config/includes.chroot/usr/share/backgrounds/
cp /tmp/eduos-branding/eduos-start.png config/includes.chroot/usr/share/pixmaps/
cp /tmp/eduos-branding/eduos-avatar.png config/includes.chroot/usr/share/pixmaps/

rm -rf /tmp/fluent-gtk
git clone --depth=1 https://github.com/vinceliuice/Fluent-gtk-theme.git /tmp/fluent-gtk
(cd /tmp/fluent-gtk && ./install.sh -d "$LB_DIR/config/includes.chroot/usr/share/themes" -c light dark -s compact --tweaks solid round)
test -d "$LB_DIR/config/includes.chroot/usr/share/themes/Fluent-round-Light-compact"
test -d "$LB_DIR/config/includes.chroot/usr/share/themes/Fluent-round-Dark-compact"

echo "=== [5/6] Configuring EduOS binaries, Edu Store Web, Windows 11 Solid XFCE & i3-7100/4GB/HDD tuning ==="
cp "$PREBUILT_DIR/edu-exe-runner" config/includes.chroot/usr/local/bin/edu-exe-runner
cp "$PREBUILT_DIR/focus-guard" config/includes.chroot/usr/local/bin/focus-guard
chmod 0755 config/includes.chroot/usr/local/bin/edu-exe-runner config/includes.chroot/usr/local/bin/focus-guard

rsync -a --exclude '__pycache__' --exclude '.runtime' "$WORK_DIR/edu-store-web" config/includes.chroot/opt/eduos/
rsync -a "$WORK_DIR/desktop-winlike" config/includes.chroot/opt/eduos/
rsync -a "$WORK_DIR/config" config/includes.chroot/opt/eduos/
rsync -a --exclude '.demo_runtime' "$WORK_DIR/demo-kit" config/includes.chroot/opt/eduos/
rsync -a "$WORK_DIR/scripts" config/includes.chroot/opt/eduos/
chmod +x config/includes.chroot/opt/eduos/desktop-winlike/scripts/*.sh
chmod +x config/includes.chroot/opt/eduos/scripts/run_demo.sh

# Hardware tuning for Intel i3-7100 + 4GB DDR4 + 1TB SATA HDD
cat > config/includes.chroot/etc/sysctl.d/99-eduos-lab-hdd.conf <<'EOF'
vm.swappiness=15
vm.vfs_cache_pressure=75
vm.dirty_ratio=15
vm.dirty_background_ratio=5
vm.dirty_writeback_centisecs=1500
vm.page-cluster=0
EOF

cat > config/includes.chroot/etc/systemd/journald.conf.d/99-eduos-volatile.conf <<'EOF'
[Journal]
Storage=volatile
RuntimeMaxUse=32M
RuntimeMaxFileSize=4M
SyncIntervalSec=120s
EOF

cat > config/includes.chroot/etc/systemd/zram-generator.conf <<'EOF'
[zram0]
zram-size = ram / 2
compression-algorithm = zstd
swap-priority = 100
EOF

cat >> config/includes.chroot/etc/environment <<'EOF'
WINEDEBUG=-all
MESA_GLSL_CACHE_DISABLE=1
WINE_LARGE_ADDRESS_AWARE=0
EDUOS_LOW_RAM=1
EDUOS_HDD_OPTIMIZED=1
EOF

cat > config/includes.chroot/usr/local/bin/edu-store-launch <<'EOF'
#!/usr/bin/env sh
URL="http://127.0.0.1:8090/"
if ! curl -fsS "http://127.0.0.1:8090/api/catalog" >/dev/null 2>&1; then
    nohup python3 /opt/eduos/edu-store-web/server.py --host 127.0.0.1 --port 8090 >/dev/null 2>&1 &
    sleep 2
fi
exec firefox-esr "$URL"
EOF
chmod 0755 config/includes.chroot/usr/local/bin/edu-store-launch

cat > config/includes.chroot/usr/local/bin/eduos-autostart-browser.sh <<'EOF'
#!/usr/bin/env sh
for _ in $(seq 1 20); do
    if curl -fsS "http://127.0.0.1:8090/api/catalog" >/dev/null 2>&1; then
        break
    fi
    sleep 1
done
exec firefox-esr --new-window "http://127.0.0.1:8090/"
EOF
chmod 0755 config/includes.chroot/usr/local/bin/eduos-autostart-browser.sh

cat > config/includes.chroot/etc/systemd/system/edu-store.service <<'EOF'
[Unit]
Description=EduOS Standalone App Store & Desktop Preview Web Service
After=network.target

[Service]
Type=simple
WorkingDirectory=/opt/eduos
ExecStart=/usr/bin/python3 /opt/eduos/edu-store-web/server.py --host 127.0.0.1 --port 8090
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
ln -sf /etc/systemd/system/edu-store.service config/includes.chroot/etc/systemd/system/multi-user.target.wants/edu-store.service

cat > config/includes.chroot/etc/firefox-esr/policies/policies.json <<'EOF'
{
  "policies": {
    "Homepage": {
      "URL": "http://127.0.0.1:8090/",
      "Locked": false,
      "StartPage": "homepage"
    },
    "OverrideFirstRunPage": "http://127.0.0.1:8090/",
    "OverridePostUpdatePage": "",
    "DontCheckDefaultBrowser": true,
    "DisableTelemetry": true,
    "DisplayBookmarksToolbar": "always",
    "ManagedBookmarks": [
      {"toplevel_name": "EduOS Học Tập"},
      {"name": "Edu Store (Kho phần mềm)", "url": "http://127.0.0.1:8090/"},
      {"name": "EduOS Desktop Preview", "url": "http://127.0.0.1:8090/desktop"},
      {"name": "OLM.VN", "url": "https://olm.vn"},
      {"name": "GeoGebra Web", "url": "https://www.geogebra.org/classic"},
      {"name": "Desmos", "url": "https://www.desmos.com/calculator"}
    ]
  }
}
EOF
cp config/includes.chroot/etc/firefox-esr/policies/policies.json config/includes.chroot/usr/lib/firefox-esr/distribution/policies.json

cat > config/includes.chroot/etc/xdg/autostart/eduos-welcome.desktop <<'EOF'
[Desktop Entry]
Version=1.0
Type=Application
Name=EduOS Edu Store Welcome
Comment=Mo kho phan mem Edu Store khi dang nhap
Exec=/usr/local/bin/eduos-autostart-browser.sh
Terminal=false
OnlyShowIn=XFCE;
EOF

cp "$WORK_DIR/demo-kit/desktop/eduos-exe-handler.desktop" config/includes.chroot/usr/share/applications/eduos-exe-handler.desktop
cp "$WORK_DIR/demo-kit/desktop/edu-store.desktop" config/includes.chroot/usr/share/applications/edu-store.desktop
cp "$WORK_DIR/demo-kit/desktop/eduos-focus-guard.desktop" config/includes.chroot/usr/share/applications/eduos-focus-guard.desktop

cat > config/includes.chroot/etc/xdg/mimeapps.list <<'EOF'
[Default Applications]
application/x-ms-dos-executable=eduos-exe-handler.desktop;
application/x-dosexec=eduos-exe-handler.desktop;
application/x-msdownload=eduos-exe-handler.desktop;
EOF
cp config/includes.chroot/etc/xdg/mimeapps.list config/includes.chroot/etc/skel/.config/mimeapps.list

# Desktop icons (Zero-Terminal workflow)
cp config/includes.chroot/usr/share/applications/edu-store.desktop config/includes.chroot/etc/skel/Desktop/Edu-Store.desktop
cp config/includes.chroot/usr/share/applications/eduos-focus-guard.desktop config/includes.chroot/etc/skel/Desktop/Focus-Guard.desktop
cp "$WORK_DIR/demo-kit/assets/sample_app/GeoGebra_VN_Setup.exe" config/includes.chroot/etc/skel/Desktop/GeoGebra_VN_Setup.exe
chmod 0755 config/includes.chroot/etc/skel/Desktop/*.desktop

# Windows 11 Solid Fluent XFCE + GTK3 CSS configuration (from desktop-winlike/configs)
cp "$CFG_DIR/gtk.css" config/includes.chroot/etc/skel/.config/gtk-3.0/gtk.css
cp "$CFG_DIR/xfce4-panel.xml" config/includes.chroot/etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml
cp "$CFG_DIR/xfwm4.xml" config/includes.chroot/etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfwm4.xml
cp "$CFG_DIR/xsettings.xml" config/includes.chroot/etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml
cp "$CFG_DIR/whiskermenu-1.rc" config/includes.chroot/etc/skel/.config/xfce4/panel/whiskermenu-1.rc
cp "$CFG_DIR/lightdm-gtk-greeter.conf" config/includes.chroot/etc/lightdm/lightdm-gtk-greeter.conf

# XFCE 4.18 bottom taskbar pinned launcher directories matching xfce4-panel.xml (plugin-2..5)
cp config/includes.chroot/usr/share/applications/edu-store.desktop config/includes.chroot/etc/skel/.config/xfce4/panel/launcher-2/edu-store.desktop
cat > config/includes.chroot/etc/skel/.config/xfce4/panel/launcher-3/thunar.desktop <<'EOF'
[Desktop Entry]
Version=1.0
Type=Application
Name=Tệp tin (Explorer)
Comment=Trình quản lý tệp EduOS
Exec=thunar
Icon=system-file-manager
Terminal=false
Categories=System;FileManager;
EOF
cat > config/includes.chroot/etc/skel/.config/xfce4/panel/launcher-4/firefox-esr.desktop <<'EOF'
[Desktop Entry]
Version=1.0
Type=Application
Name=Firefox EduOS
Comment=Trình duyệt học tập EduOS
Exec=firefox-esr http://127.0.0.1:8090/
Icon=firefox-esr
Terminal=false
Categories=Network;WebBrowser;
EOF
cp config/includes.chroot/usr/share/applications/eduos-focus-guard.desktop config/includes.chroot/etc/skel/.config/xfce4/panel/launcher-5/eduos-focus-guard.desktop

cat > config/includes.chroot/etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-desktop.xml <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<channel name="xfce4-desktop" version="1.0">
  <property name="desktop-icons" type="empty">
    <property name="icon-size" type="uint" value="44"/>
    <property name="file-icons" type="empty">
      <property name="show-filesystem" type="bool" value="false"/>
      <property name="show-home" type="bool" value="true"/>
      <property name="show-trash" type="bool" value="true"/>
      <property name="show-removable" type="bool" value="true"/>
    </property>
  </property>
  <property name="backdrop" type="empty">
    <property name="screen0" type="empty">
      <property name="monitor0" type="empty">
        <property name="workspace0" type="empty">
          <property name="color-style" type="int" value="0"/>
          <property name="image-style" type="int" value="5"/>
          <property name="last-image" type="string" value="/usr/share/backgrounds/eduos-bloom-light.png"/>
        </property>
      </property>
      <property name="monitorVirtual-1" type="empty">
        <property name="workspace0" type="empty">
          <property name="color-style" type="int" value="0"/>
          <property name="image-style" type="int" value="5"/>
          <property name="last-image" type="string" value="/usr/share/backgrounds/eduos-bloom-light.png"/>
        </property>
      </property>
      <property name="monitorVirtual1" type="empty">
        <property name="workspace0" type="empty">
          <property name="color-style" type="int" value="0"/>
          <property name="image-style" type="int" value="5"/>
          <property name="last-image" type="string" value="/usr/share/backgrounds/eduos-bloom-light.png"/>
        </property>
      </property>
      <property name="monitorHDMI-1" type="empty">
        <property name="workspace0" type="empty">
          <property name="color-style" type="int" value="0"/>
          <property name="image-style" type="int" value="5"/>
          <property name="last-image" type="string" value="/usr/share/backgrounds/eduos-bloom-light.png"/>
        </property>
      </property>
    </property>
  </property>
</channel>
EOF

cat > config/includes.chroot/etc/lightdm/lightdm.conf.d/50-eduos-autologin.conf <<'EOF'
[Seat:*]
autologin-user=hocsinh
autologin-user-timeout=0
autologin-session=xfce
user-session=xfce
greeter-hide-users=false
EOF

cat > config/hooks/live/0100-eduos-setup.hook.chroot <<'EOF'
#!/bin/sh
set -e

sed -i 's/^# *\(vi_VN.UTF-8 UTF-8\)/\1/' /etc/locale.gen
sed -i 's/^# *\(en_US.UTF-8 UTF-8\)/\1/' /etc/locale.gen
locale-gen

if ! id -u hocsinh >/dev/null 2>&1; then
    useradd -m -s /bin/bash -c "Hoc sinh EduOS" -G audio,video,cdrom hocsinh
fi
gpasswd -d hocsinh sudo >/dev/null 2>&1 || true
if ! id -u giaovien >/dev/null 2>&1; then
    useradd -m -s /bin/bash -c "Giao vien Quan tri EduOS" -G sudo,audio,video,cdrom giaovien
fi
for grp in plugdev netdev dip; do
    if getent group "$grp" >/dev/null 2>&1; then
        usermod -aG "$grp" hocsinh || true
        usermod -aG "$grp" giaovien || true
    fi
done

# No static passwords: generate per build. The teacher password can be supplied
# via TRUEOS_TEACHER_PASSWORD; otherwise it is stored root-only in the image.
_hpw=$(python3 -c "import secrets;print(secrets.token_urlsafe(18))" 2>/dev/null || head -c 24 /dev/urandom | base64 | tr -d "\n=+/")
_tpw="${TRUEOS_TEACHER_PASSWORD:-}"
if [ -z "$_tpw" ]; then
    _tpw=$(python3 -c "import secrets;print(secrets.token_urlsafe(18))" 2>/dev/null || head -c 24 /dev/urandom | base64 | tr -d "\n=+/")
fi
echo "hocsinh:$_hpw" | chpasswd
echo "giaovien:$_tpw" | chpasswd
printf "TrueOS local account passwords (root-only)\nhocsinh=%s\ngiaovien=%s\n" "$_hpw" "$_tpw" > /root/trueos-accounts.txt
chmod 600 /root/trueos-accounts.txt
test "$(stat -c '%a' /root/trueos-accounts.txt)" = 600
passwd -l root >/dev/null 2>&1 || true
root_state="$(passwd -S root 2>/dev/null || true)"
echo "$root_state" | grep -qE '^root[[:space:]]+L' || {
    echo "ERROR: root account is not locked in the generated rootfs" >&2
    exit 1
}

mkdir -p /home/hocsinh/Desktop /home/giaovien/Desktop
cp -r /etc/skel/. /home/hocsinh/
cp -r /etc/skel/. /home/giaovien/

cat > /home/hocsinh/Desktop/Thong_Tin_Tai_Khoan.txt <<'ACCEOF'
=== THONG TIN TRUEOS (THPT XUAN PHUONG) ===
1. Hoc sinh: tu dong dang nhap; mat khau khong duoc hien thi
2. Giao vien: mat khau tao ngau nhien moi build, root-only
3. Root: tai khoan bi khoa
4. Edu Store Web App: http://127.0.0.1:8090/
5. EduOS Desktop Preview: http://127.0.0.1:8090/desktop
ACCEOF
cp /home/hocsinh/Desktop/Thong_Tin_Tai_Khoan.txt /home/giaovien/Desktop/Thong_Tin_Tai_Khoan.txt

chown -R hocsinh:hocsinh /home/hocsinh
chown -R giaovien:giaovien /home/giaovien
update-desktop-database /usr/share/applications || true
chmod -R a+rX /opt/eduos
EOF
chmod 0755 config/hooks/live/0100-eduos-setup.hook.chroot

echo "=== [6/6] Building ISO with lb build (gzip) ==="
lb build

ISO_BUILT="$LB_DIR/live-image-amd64.hybrid.iso"
test -s "$ISO_BUILT" || { echo "Expected ISO not found: $ISO_BUILT" >&2; exit 1; }
cp "$ISO_BUILT" "$OUT_DIR/EduOS-v1.0-amd64.iso"
(cd "$OUT_DIR" && sha256sum EduOS-v1.0-amd64.iso > EduOS-v1.0-amd64.iso.sha256)
ls -lh "$OUT_DIR"
cat "$OUT_DIR/EduOS-v1.0-amd64.iso.sha256"
