#!/usr/bin/env bash
set -euo pipefail

export DEBIAN_FRONTEND=noninteractive

WORK_DIR="${WORK_DIR:-/work}"
PREBUILT_DIR="$WORK_DIR/iso-builder/prebuilt"
OUT_DIR="$WORK_DIR/iso-builder/out"
LB_DIR="/tmp/trueedu-lb"

echo "=== [1/5] Checking prebuilt TrueEdu Rust binaries ==="
test -x "$PREBUILT_DIR/trueedu-exe-runner" || { echo "Missing trueedu-exe-runner" >&2; exit 1; }
test -x "$PREBUILT_DIR/trueedu-focus-guard" || { echo "Missing trueedu-focus-guard" >&2; exit 1; }

echo "=== [2/5] Installing live-build toolchain inside Debian Bookworm container ==="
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
    python3

echo "=== [3/5] Configuring live-build for TrueEdu OS (Debian 12 + XFCE) ==="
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
    --bootappend-live "boot=live components live-config.nocomponents=user-setup,lightdm locales=vi_VN.UTF-8 timezone=Asia/Ho_Chi_Minh keyboard-layouts=us hostname=trueedu" \
    --iso-application "TrueEdu OS" \
    --iso-volume "TRUEEDU_OS_V1" \
    --iso-publisher "TrueEdu Team - THPT Xuan Phuong"

mkdir -p \
    config/package-lists \
    config/hooks/live \
    config/includes.chroot/usr/local/bin \
    config/includes.chroot/opt/trueedu \
    config/includes.chroot/etc/systemd/system/multi-user.target.wants \
    config/includes.chroot/etc/firefox-esr/policies \
    config/includes.chroot/usr/lib/firefox-esr/distribution \
    config/includes.chroot/etc/xdg/autostart \
    config/includes.chroot/usr/share/applications \
    config/includes.chroot/usr/share/backgrounds \
    config/includes.chroot/etc/skel/Desktop \
    config/includes.chroot/etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml \
    config/includes.chroot/etc/lightdm/lightdm.conf.d

cat > config/package-lists/trueedu.list.chroot <<'EOF'
linux-image-amd64
live-boot
live-config
live-config-systemd
systemd-sysv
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
thunar
mousepad
fonts-noto-core
fonts-dejavu
fonts-liberation
policykit-1-gnome
firefox-esr
wine
wine64
python3
python3-numpy
python3-scipy
thonny
ibus
ibus-unikey
EOF

echo "=== [4/5] Copying TrueEdu binaries, TrueEdu Hub portal, and desktop integration ==="
cp "$PREBUILT_DIR/trueedu-exe-runner" config/includes.chroot/usr/local/bin/trueedu-exe-runner
cp "$PREBUILT_DIR/trueedu-focus-guard" config/includes.chroot/usr/local/bin/trueedu-focus-guard
chmod 0755 config/includes.chroot/usr/local/bin/trueedu-exe-runner config/includes.chroot/usr/local/bin/trueedu-focus-guard

rsync -a --exclude '__pycache__' --exclude '.runtime' "$WORK_DIR/web-portal" config/includes.chroot/opt/trueedu/
rsync -a "$WORK_DIR/config" config/includes.chroot/opt/trueedu/
rsync -a --exclude '__pycache__' --exclude '.demo_runtime' "$WORK_DIR/demo-kit" config/includes.chroot/opt/trueedu/
mkdir -p config/includes.chroot/opt/trueedu/ai-kaggle
rsync -a "$WORK_DIR/ai-kaggle/data" config/includes.chroot/opt/trueedu/ai-kaggle/
rsync -a --exclude '__pycache__' "$WORK_DIR/ai-kaggle/scripts" config/includes.chroot/opt/trueedu/ai-kaggle/
rsync -a "$WORK_DIR/ai-kaggle/artifacts" config/includes.chroot/opt/trueedu/ai-kaggle/
chmod +x config/includes.chroot/opt/trueedu/web-portal/trueedu-apply-profile.sh
chmod +x config/includes.chroot/opt/trueedu/demo-kit/scripts/run_demo.sh

cat > config/includes.chroot/usr/local/bin/trueedu-hub-launch <<'EOF'
#!/usr/bin/env sh
URL="http://127.0.0.1:8765/"
if ! curl -fsS "http://127.0.0.1:8765/api/bootstrap" >/dev/null 2>&1; then
    nohup python3 /opt/trueedu/web-portal/trueedu_hub.py --host 0.0.0.0 --port 8765 --live-mode >/tmp/trueedu-hub.log 2>&1 &
    sleep 2
fi
exec firefox-esr "$URL"
EOF
chmod 0755 config/includes.chroot/usr/local/bin/trueedu-hub-launch

cat > config/includes.chroot/usr/local/bin/trueedu-autostart-browser.sh <<'EOF'
#!/usr/bin/env sh
for _ in $(seq 1 20); do
    if curl -fsS "http://127.0.0.1:8765/api/bootstrap" >/dev/null 2>&1; then
        break
    fi
    sleep 1
done
exec firefox-esr --new-window "http://127.0.0.1:8765/"
EOF
chmod 0755 config/includes.chroot/usr/local/bin/trueedu-autostart-browser.sh

cat > config/includes.chroot/etc/systemd/system/trueedu-hub.service <<'EOF'
[Unit]
Description=TrueEdu Hub Default Study & Customization Portal
After=network.target

[Service]
Type=simple
WorkingDirectory=/opt/trueedu
ExecStart=/usr/bin/python3 /opt/trueedu/web-portal/trueedu_hub.py --host 0.0.0.0 --port 8765 --live-mode --allow-live-apt
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
ln -sf /etc/systemd/system/trueedu-hub.service config/includes.chroot/etc/systemd/system/multi-user.target.wants/trueedu-hub.service

cat > config/includes.chroot/etc/firefox-esr/policies/policies.json <<'EOF'
{
  "policies": {
    "Homepage": {
      "URL": "http://127.0.0.1:8765/",
      "Locked": false,
      "StartPage": "homepage"
    },
    "OverrideFirstRunPage": "http://127.0.0.1:8765/",
    "OverridePostUpdatePage": "",
    "DontCheckDefaultBrowser": true,
    "DisableTelemetry": true,
    "DisplayBookmarksToolbar": "always",
    "ManagedBookmarks": [
      {"toplevel_name": "TrueEdu Học Tập"},
      {"name": "TrueEdu Hub (Trang Chủ)", "url": "http://127.0.0.1:8765/"},
      {"name": "OLM.VN", "url": "https://olm.vn"},
      {"name": "Hocmai.vn", "url": "https://hocmai.vn"},
      {"name": "GeoGebra Web", "url": "https://www.geogebra.org/classic"},
      {"name": "Desmos", "url": "https://www.desmos.com/calculator"},
      {"name": "Khan Academy", "url": "https://www.khanacademy.org"}
    ]
  }
}
EOF
cp config/includes.chroot/etc/firefox-esr/policies/policies.json config/includes.chroot/usr/lib/firefox-esr/distribution/policies.json

cat > config/includes.chroot/etc/xdg/autostart/trueedu-welcome.desktop <<'EOF'
[Desktop Entry]
Version=1.0
Type=Application
Name=TrueEdu Hub Welcome
Comment=Mo trang web mac dinh TrueEdu Hub khi dang nhap
Exec=/usr/local/bin/trueedu-autostart-browser.sh
Terminal=false
OnlyShowIn=XFCE;
EOF

cp "$WORK_DIR/demo-kit/desktop/trueedu-exe-handler.desktop" config/includes.chroot/usr/share/applications/trueedu-exe-handler.desktop
cp "$WORK_DIR/demo-kit/desktop/trueedu-hub.desktop" config/includes.chroot/usr/share/applications/trueedu-hub.desktop

cat > config/includes.chroot/etc/xdg/mimeapps.list <<'EOF'
[Default Applications]
application/x-ms-dos-executable=trueedu-exe-handler.desktop;
application/x-dosexec=trueedu-exe-handler.desktop;
application/x-msdownload=trueedu-exe-handler.desktop;
EOF
cp config/includes.chroot/etc/xdg/mimeapps.list config/includes.chroot/etc/skel/.config/mimeapps.list

cp config/includes.chroot/usr/share/applications/trueedu-hub.desktop config/includes.chroot/etc/skel/Desktop/TrueEdu-Hub.desktop
cp "$WORK_DIR/demo-kit/assets/sample_app/GeoGebra_VN_Setup.exe" config/includes.chroot/etc/skel/Desktop/GeoGebra_VN_Setup.exe
cat > config/includes.chroot/etc/skel/Desktop/TrueEdu-Demo.desktop <<'EOF'
[Desktop Entry]
Version=1.0
Type=Application
Name=TrueEdu CLI Demo (3 Buoc)
Comment=Chay kich ban kiem thu nhanh TrueEdu Focus Guard, .exe Runner & AI
Exec=xfce4-terminal -e "sh -c 'sh /opt/trueedu/demo-kit/scripts/run_demo.sh --fast; echo; echo Nhan Enter de dong cua so...; read _'"
Terminal=false
Categories=Education;
EOF
chmod 0755 config/includes.chroot/etc/skel/Desktop/*.desktop

cat > config/includes.chroot/usr/share/backgrounds/trueedu-wallpaper.svg <<'EOF'
<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1080" viewBox="0 0 1920 1080">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#071124"/>
      <stop offset="55%" stop-color="#0f2342"/>
      <stop offset="100%" stop-color="#08182b"/>
    </linearGradient>
    <radialGradient id="glow" cx="72%" cy="32%" r="48%">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="#38bdf8" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <rect width="1920" height="1080" fill="url(#bg)"/>
  <rect width="1920" height="1080" fill="url(#glow)"/>
  <text x="960" y="510" text-anchor="middle" fill="#e0f2fe" font-family="DejaVu Sans, sans-serif" font-size="96" font-weight="bold">TrueEdu OS</text>
  <text x="960" y="575" text-anchor="middle" fill="#7dd3fc" font-family="DejaVu Sans, sans-serif" font-size="30">He dieu hanh hoc tap AI - Zero-Terminal .exe - THPT Xuan Phuong</text>
</svg>
EOF

cat > config/includes.chroot/etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-desktop.xml <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<channel name="xfce4-desktop" version="1.0">
  <property name="backdrop" type="empty">
    <property name="screen0" type="empty">
      <property name="monitorVirtual-1" type="empty">
        <property name="workspace0" type="empty">
          <property name="color-style" type="int" value="0"/>
          <property name="image-style" type="int" value="5"/>
          <property name="last-image" type="string" value="/usr/share/backgrounds/trueedu-wallpaper.svg"/>
        </property>
      </property>
      <property name="monitorVirtual1" type="empty">
        <property name="workspace0" type="empty">
          <property name="color-style" type="int" value="0"/>
          <property name="image-style" type="int" value="5"/>
          <property name="last-image" type="string" value="/usr/share/backgrounds/trueedu-wallpaper.svg"/>
        </property>
      </property>
      <property name="monitor0" type="empty">
        <property name="workspace0" type="empty">
          <property name="color-style" type="int" value="0"/>
          <property name="image-style" type="int" value="5"/>
          <property name="last-image" type="string" value="/usr/share/backgrounds/trueedu-wallpaper.svg"/>
        </property>
      </property>
    </property>
  </property>
</channel>
EOF

cat > config/includes.chroot/etc/lightdm/lightdm.conf.d/50-trueedu-autologin.conf <<'EOF'
[Seat:*]
autologin-user=hocsinh
autologin-user-timeout=0
autologin-session=xfce
user-session=xfce
EOF

cat > config/hooks/live/0100-trueedu-setup.hook.chroot <<'EOF'
#!/bin/sh
set -e

sed -i 's/^# *\(vi_VN.UTF-8 UTF-8\)/\1/' /etc/locale.gen
sed -i 's/^# *\(en_US.UTF-8 UTF-8\)/\1/' /etc/locale.gen
locale-gen

if ! id -u hocsinh >/dev/null 2>&1; then
    useradd -m -s /bin/bash -c "Hoc sinh TrueEdu" -G sudo,audio,video,cdrom hocsinh
fi
for grp in plugdev netdev dip; do
    if getent group "$grp" >/dev/null 2>&1; then
        usermod -aG "$grp" hocsinh
    fi
done
cp -rn /etc/skel/. /home/hocsinh/ || true
echo "hocsinh:live" | chpasswd
echo "root:trueedu" | chpasswd
mkdir -p /etc/sudoers.d
echo "hocsinh ALL=(ALL) NOPASSWD: ALL" > /etc/sudoers.d/trueedu-hocsinh
chmod 0440 /etc/sudoers.d/trueedu-hocsinh
chown -R hocsinh:hocsinh /home/hocsinh
id hocsinh
test -f /home/hocsinh/Desktop/TrueEdu-Hub.desktop

update-desktop-database /usr/share/applications || true
chmod -R a+rX /opt/trueedu
chmod -R a+rwX /opt/trueedu/config /opt/trueedu/web-portal /opt/trueedu/demo-kit
EOF
chmod 0755 config/hooks/live/0100-trueedu-setup.hook.chroot

echo "=== [5/5] Building ISO with lb build ==="
lb build

ISO_BUILT="$LB_DIR/live-image-amd64.hybrid.iso"
test -s "$ISO_BUILT" || { echo "Expected ISO not found: $ISO_BUILT" >&2; exit 1; }
cp "$ISO_BUILT" "$OUT_DIR/TrueEdu-OS-v1.0-amd64.iso"
(cd "$OUT_DIR" && sha256sum TrueEdu-OS-v1.0-amd64.iso > TrueEdu-OS-v1.0-amd64.iso.sha256)
ls -lh "$OUT_DIR"
cat "$OUT_DIR/TrueEdu-OS-v1.0-amd64.iso.sha256"
