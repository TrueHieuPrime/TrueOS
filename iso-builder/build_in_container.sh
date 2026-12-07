#!/usr/bin/env bash
set -euo pipefail

export DEBIAN_FRONTEND=noninteractive

WORK_DIR="${WORK_DIR:-/work}"
PREBUILT_DIR="$WORK_DIR/iso-builder/prebuilt"
OUT_DIR="$WORK_DIR/iso-builder/out"
LB_DIR="/tmp/trueedu-lb"

echo "=== [1/6] Checking prebuilt TrueEdu Rust binaries ==="
test -x "$PREBUILT_DIR/trueedu-exe-runner" || { echo "Missing trueedu-exe-runner" >&2; exit 1; }
test -x "$PREBUILT_DIR/trueedu-focus-guard" || { echo "Missing trueedu-focus-guard" >&2; exit 1; }

echo "=== [2/6] Installing live-build + GUI theme build tools inside Debian Bookworm container ==="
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
    python3-pil \
    python3-numpy

echo "=== [3/6] Configuring live-build for TrueEdu OS (Debian 12 + Windows 11 Fluent GUI) ==="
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
    config/includes.chroot/usr/share/pixmaps \
    config/includes.chroot/usr/share/themes \
    config/includes.chroot/usr/share/icons \
    config/includes.chroot/etc/skel/Desktop \
    config/includes.chroot/etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml \
    config/includes.chroot/etc/skel/.config/xfce4/panel/launcher-11 \
    config/includes.chroot/etc/skel/.config/xfce4/panel/launcher-12 \
    config/includes.chroot/etc/skel/.config/xfce4/panel/launcher-13 \
    config/includes.chroot/etc/skel/.config/xfce4/panel/launcher-14 \
    config/includes.chroot/etc/skel/.config/xfce4/panel/launcher-15 \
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
arc-theme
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
python3-numpy
python3-scipy
thonny
ibus
ibus-unikey
EOF

echo "=== [4/6] Generating Windows 11 Bloom branding & installing Fluent GTK/Icon themes ==="
python3 "$WORK_DIR/iso-builder/assets/generate_branding.py" --out-dir /tmp/trueedu-branding
cp /tmp/trueedu-branding/trueedu-wallpaper-dark.png config/includes.chroot/usr/share/backgrounds/
cp /tmp/trueedu-branding/trueedu-wallpaper-light.png config/includes.chroot/usr/share/backgrounds/
cp /tmp/trueedu-branding/trueedu-start.png config/includes.chroot/usr/share/pixmaps/
cp /tmp/trueedu-branding/trueedu-avatar.png config/includes.chroot/usr/share/pixmaps/

rm -rf /tmp/fluent-gtk /tmp/fluent-icons
git clone --depth=1 https://github.com/vinceliuice/Fluent-gtk-theme.git /tmp/fluent-gtk
(cd /tmp/fluent-gtk && ./install.sh -d "$LB_DIR/config/includes.chroot/usr/share/themes" -t default -s compact --tweaks round)
test -d "$LB_DIR/config/includes.chroot/usr/share/themes/Fluent-round-Dark-compact"
test -d "$LB_DIR/config/includes.chroot/usr/share/themes/Fluent-round-Light-compact"

git clone --depth=1 https://github.com/vinceliuice/Fluent-icon-theme.git /tmp/fluent-icons
(cd /tmp/fluent-icons && ./install.sh -d "$LB_DIR/config/includes.chroot/usr/share/icons")
test -d "$LB_DIR/config/includes.chroot/usr/share/icons/Fluent-dark"
test -d "$LB_DIR/config/includes.chroot/usr/share/icons/Fluent"

echo "=== [5/6] Configuring TrueEdu binaries, TrueEdu Hub, Windows 11 Taskbar & LightDM ==="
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
    nohup python3 /opt/trueedu/web-portal/trueedu_hub.py --host 0.0.0.0 --port 8765 --live-mode --allow-live-apt >/tmp/trueedu-hub.log 2>&1 &
    sleep 2
fi
exec firefox-esr "$URL"
EOF
chmod 0755 config/includes.chroot/usr/local/bin/trueedu-hub-launch

cat > config/includes.chroot/usr/local/bin/trueedu-autostart-browser.sh <<'EOF'
#!/usr/bin/env sh
for _ in $(seq 1 25); do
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

# Desktop icons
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
Icon=utilities-terminal
Categories=Education;
EOF
chmod 0755 config/includes.chroot/etc/skel/Desktop/*.desktop

# Windows 11 Centered Taskbar Launcher items
cat > config/includes.chroot/etc/skel/.config/xfce4/panel/launcher-11/trueedu-hub.desktop <<'EOF'
[Desktop Entry]
Version=1.0
Type=Application
Name=TrueEdu Hub
Comment=Cong hoc tap, cap nhat phan mem & tuy bien sau
Exec=trueedu-hub-launch
Icon=web-browser
Terminal=false
Categories=Education;
EOF

cat > config/includes.chroot/etc/skel/.config/xfce4/panel/launcher-12/thunar.desktop <<'EOF'
[Desktop Entry]
Version=1.0
Type=Application
Name=Tệp tin (Explorer)
Comment=Trinh quan ly tep tin TrueEdu
Exec=thunar
Icon=system-file-manager
Terminal=false
Categories=System;FileManager;
EOF

cat > config/includes.chroot/etc/skel/.config/xfce4/panel/launcher-13/firefox-esr.desktop <<'EOF'
[Desktop Entry]
Version=1.0
Type=Application
Name=Firefox TrueEdu
Comment=Trinh duyet hoc tap mac dinh TrueEdu
Exec=firefox-esr http://127.0.0.1:8765/
Icon=firefox-esr
Terminal=false
Categories=Network;WebBrowser;
EOF

cat > config/includes.chroot/etc/skel/.config/xfce4/panel/launcher-14/thonny.desktop <<'EOF'
[Desktop Entry]
Version=1.0
Type=Application
Name=Thonny Python IDE
Comment=Lap trinh Python cho hoc sinh THPT
Exec=thonny
Icon=thonny
Terminal=false
Categories=Development;Education;
EOF

cat > config/includes.chroot/etc/skel/.config/xfce4/panel/launcher-15/xfce4-terminal.desktop <<'EOF'
[Desktop Entry]
Version=1.0
Type=Application
Name=Terminal
Comment=Cua so dong lenh he thong
Exec=xfce4-terminal
Icon=utilities-terminal
Terminal=false
Categories=System;TerminalEmulator;
EOF

# WhiskerMenu (Windows 11 Start Menu style)
cat > config/includes.chroot/etc/skel/.config/xfce4/panel/whiskermenu-1.rc <<'EOF'
favorites=trueedu-hub.desktop,firefox-esr.desktop,thunar.desktop,thonny.desktop,xfce4-terminal.desktop
recent=
button-icon=/usr/share/pixmaps/trueedu-start.png
button-title=TrueEdu
button-single-row=false
show-button-title=false
show-button-icon=true
launcher-show-name=true
launcher-show-description=false
launcher-show-tooltip=true
launcher-icon-size=3
hover-switch-category=true
category-show-name=true
category-icon-size=1
sort-categories=true
view-mode=1
default-category=0
recent-items-max=8
favorites-in-recent=true
position-search-alternate=true
position-commands-alternate=true
position-categories-alternate=true
stay-on-focus-out=false
menu-width=580
menu-height=520
menu-opacity=95
command-settings=xfce4-settings-manager
show-command-settings=true
command-lockscreen=xflock4
show-command-lockscreen=true
command-switchuser=dm-tool switch-to-greeter
show-command-switchuser=true
command-logout=xfce4-session-logout
show-command-logout=true
command-restart=xfce4-session-logout --reboot
show-command-restart=true
command-shutdown=xfce4-session-logout --halt
show-command-shutdown=true
EOF

# Windows 11 Centered Bottom Taskbar (xfce4-panel.xml)
cat > config/includes.chroot/etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<channel name="xfce4-panel" version="1.0">
  <property name="configver" type="int" value="2"/>
  <property name="panels" type="array">
    <value type="int" value="1"/>
    <property name="dark-mode" type="bool" value="true"/>
    <property name="panel-1" type="empty">
      <property name="position" type="string" value="p=8;x=0;y=0"/>
      <property name="length" type="uint" value="100"/>
      <property name="position-locked" type="bool" value="true"/>
      <property name="size" type="uint" value="46"/>
      <property name="icon-size" type="uint" value="26"/>
      <property name="background-style" type="uint" value="1"/>
      <property name="background-rgba" type="array">
        <value type="double" value="0.06"/>
        <value type="double" value="0.09"/>
        <value type="double" value="0.16"/>
        <value type="double" value="0.90"/>
      </property>
      <property name="plugin-ids" type="array">
        <value type="int" value="2"/>
        <value type="int" value="1"/>
        <value type="int" value="11"/>
        <value type="int" value="12"/>
        <value type="int" value="13"/>
        <value type="int" value="14"/>
        <value type="int" value="15"/>
        <value type="int" value="3"/>
        <value type="int" value="4"/>
        <value type="int" value="5"/>
        <value type="int" value="6"/>
        <value type="int" value="7"/>
        <value type="int" value="8"/>
      </property>
    </property>
  </property>
  <property name="plugins" type="empty">
    <property name="plugin-1" type="string" value="whiskermenu"/>
    <property name="plugin-2" type="string" value="separator">
      <property name="expand" type="bool" value="true"/>
      <property name="style" type="uint" value="0"/>
    </property>
    <property name="plugin-11" type="string" value="launcher">
      <property name="items" type="array">
        <value type="string" value="trueedu-hub.desktop"/>
      </property>
    </property>
    <property name="plugin-12" type="string" value="launcher">
      <property name="items" type="array">
        <value type="string" value="thunar.desktop"/>
      </property>
    </property>
    <property name="plugin-13" type="string" value="launcher">
      <property name="items" type="array">
        <value type="string" value="firefox-esr.desktop"/>
      </property>
    </property>
    <property name="plugin-14" type="string" value="launcher">
      <property name="items" type="array">
        <value type="string" value="thonny.desktop"/>
      </property>
    </property>
    <property name="plugin-15" type="string" value="launcher">
      <property name="items" type="array">
        <value type="string" value="xfce4-terminal.desktop"/>
      </property>
    </property>
    <property name="plugin-3" type="string" value="tasklist">
      <property name="grouping" type="uint" value="1"/>
      <property name="show-labels" type="bool" value="false"/>
      <property name="flat-buttons" type="bool" value="true"/>
      <property name="show-handle" type="bool" value="false"/>
    </property>
    <property name="plugin-4" type="string" value="separator">
      <property name="expand" type="bool" value="true"/>
      <property name="style" type="uint" value="0"/>
    </property>
    <property name="plugin-5" type="string" value="systray">
      <property name="square-icons" type="bool" value="true"/>
      <property name="icon-size" type="int" value="20"/>
    </property>
    <property name="plugin-6" type="string" value="pulseaudio">
      <property name="enable-keyboard-shortcuts" type="bool" value="true"/>
    </property>
    <property name="plugin-7" type="string" value="clock">
      <property name="mode" type="uint" value="2"/>
      <property name="digital-layout" type="uint" value="3"/>
      <property name="digital-time-format" type="string" value="%H:%M"/>
      <property name="digital-date-format" type="string" value="%d/%m/%Y"/>
      <property name="digital-time-font" type="string" value="Roboto Medium 9"/>
      <property name="digital-date-font" type="string" value="Roboto 8"/>
    </property>
    <property name="plugin-8" type="string" value="showdesktop"/>
  </property>
</channel>
EOF

# Windows 11 GTK Theme, Fluent Icons, Bibata Cursor, Roboto Typography
cat > config/includes.chroot/etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<channel name="xsettings" version="1.0">
  <property name="Net" type="empty">
    <property name="ThemeName" type="string" value="Fluent-round-Dark-compact"/>
    <property name="IconThemeName" type="string" value="Fluent-dark"/>
    <property name="DoubleClickTime" type="int" value="400"/>
    <property name="EnableEventSounds" type="bool" value="false"/>
  </property>
  <property name="Gtk" type="empty">
    <property name="CursorThemeName" type="string" value="Bibata-Modern-Classic"/>
    <property name="CursorThemeSize" type="int" value="24"/>
    <property name="FontName" type="string" value="Roboto 10"/>
    <property name="MonospaceFontName" type="string" value="DejaVu Sans Mono 10"/>
    <property name="DecorationLayout" type="string" value=":minimize,maximize,close"/>
    <property name="ButtonImages" type="bool" value="true"/>
    <property name="MenuImages" type="bool" value="true"/>
  </property>
  <property name="Xft" type="empty">
    <property name="Antialias" type="int" value="1"/>
    <property name="Hinting" type="int" value="1"/>
    <property name="HintStyle" type="string" value="hintslight"/>
    <property name="RGBA" type="string" value="rgb"/>
    <property name="DPI" type="int" value="96"/>
  </property>
</channel>
EOF

# XFWM4 Rounded Fluent Window Decorations, Shadows & Aero Snap
cat > config/includes.chroot/etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfwm4.xml <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<channel name="xfwm4" version="1.0">
  <property name="general" type="empty">
    <property name="theme" type="string" value="Fluent-round-Dark-compact"/>
    <property name="button_layout" type="string" value="O|HMC"/>
    <property name="title_font" type="string" value="Roboto Medium 10"/>
    <property name="title_alignment" type="string" value="center"/>
    <property name="use_compositing" type="bool" value="true"/>
    <property name="show_frame_shadow" type="bool" value="true"/>
    <property name="show_popup_shadow" type="bool" value="true"/>
    <property name="tile_on_move" type="bool" value="true"/>
    <property name="frame_opacity" type="int" value="100"/>
    <property name="workspace_count" type="int" value="2"/>
  </property>
</channel>
EOF

# XFCE Desktop Bloom Wallpaper & Clean Desktop Icons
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
      <property name="monitorVirtual-1" type="empty">
        <property name="workspace0" type="empty">
          <property name="color-style" type="int" value="0"/>
          <property name="image-style" type="int" value="5"/>
          <property name="last-image" type="string" value="/usr/share/backgrounds/trueedu-wallpaper-dark.png"/>
        </property>
      </property>
      <property name="monitorVirtual1" type="empty">
        <property name="workspace0" type="empty">
          <property name="color-style" type="int" value="0"/>
          <property name="image-style" type="int" value="5"/>
          <property name="last-image" type="string" value="/usr/share/backgrounds/trueedu-wallpaper-dark.png"/>
        </property>
      </property>
      <property name="monitor0" type="empty">
        <property name="workspace0" type="empty">
          <property name="color-style" type="int" value="0"/>
          <property name="image-style" type="int" value="5"/>
          <property name="last-image" type="string" value="/usr/share/backgrounds/trueedu-wallpaper-dark.png"/>
        </property>
      </property>
      <property name="monitorHDMI-1" type="empty">
        <property name="workspace0" type="empty">
          <property name="color-style" type="int" value="0"/>
          <property name="image-style" type="int" value="5"/>
          <property name="last-image" type="string" value="/usr/share/backgrounds/trueedu-wallpaper-dark.png"/>
        </property>
      </property>
      <property name="monitorDP-1" type="empty">
        <property name="workspace0" type="empty">
          <property name="color-style" type="int" value="0"/>
          <property name="image-style" type="int" value="5"/>
          <property name="last-image" type="string" value="/usr/share/backgrounds/trueedu-wallpaper-dark.png"/>
        </property>
      </property>
    </property>
  </property>
</channel>
EOF

# Modern Windows-11-style LightDM GTK Greeter
cat > config/includes.chroot/etc/lightdm/lightdm-gtk-greeter.conf <<'EOF'
[greeter]
background=/usr/share/backgrounds/trueedu-wallpaper-dark.png
theme-name=Fluent-round-Dark-compact
icon-theme-name=Fluent-dark
cursor-theme-name=Bibata-Modern-Classic
font-name=Roboto 11
xft-antialias=true
xft-hintstyle=hintslight
xft-rgba=rgb
default-user-image=/usr/share/pixmaps/trueedu-avatar.png
position=50%,center 55%,center
clock-format=%H:%M  •  %d/%m/%Y
indicators=~host;~spacer;~clock;~spacer;~session;~a11y;~power
user-background=false
EOF

cat > config/includes.chroot/etc/lightdm/lightdm.conf.d/50-trueedu-autologin.conf <<'EOF'
[Seat:*]
autologin-user=hocsinh
autologin-user-timeout=0
autologin-session=xfce
user-session=xfce
greeter-hide-users=false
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
if ! id -u giaovien >/dev/null 2>&1; then
    useradd -m -s /bin/bash -c "Giao vien Quan tri TrueEdu" -G sudo,audio,video,cdrom giaovien
fi
for grp in plugdev netdev dip; do
    if getent group "$grp" >/dev/null 2>&1; then
        usermod -aG "$grp" hocsinh || true
        usermod -aG "$grp" giaovien || true
    fi
done

echo "hocsinh:123456" | chpasswd
echo "giaovien:TrueEdu@2026" | chpasswd
echo "root:TrueEdu@Root2026" | chpasswd

mkdir -p /etc/sudoers.d
cat > /etc/sudoers.d/trueedu-accounts <<'SUDOEOF'
hocsinh ALL=(ALL) NOPASSWD: ALL
giaovien ALL=(ALL) NOPASSWD: ALL
SUDOEOF
chmod 0440 /etc/sudoers.d/trueedu-accounts

mkdir -p /home/hocsinh/Desktop /home/giaovien/Desktop
cp -r /etc/skel/. /home/hocsinh/
cp -r /etc/skel/. /home/giaovien/

cat > /home/hocsinh/Desktop/Thong_Tin_Tai_Khoan.txt <<'ACCEOF'
=== THONG TIN TAI KHOAN TRUEEDU OS (THPT XUAN PHUONG) ===

1. Tai khoan Hoc sinh (Tu dong dang nhap):
   - Username : hocsinh
   - Password : 123456
   - Quyen    : Nguoi dung tieu chuan + sudo demo

2. Tai khoan Giao vien / Quan tri phong may:
   - Username : giaovien
   - Password : TrueEdu@2026
   - Quyen    : Quan tri vien (sudo)

3. Tai khoan He thong (Root):
   - Username : root
   - Password : TrueEdu@Root2026

4. Cong hoc tap mac dinh (TrueEdu Hub):
   - URL trong VM : http://127.0.0.1:8765/
ACCEOF
cp /home/hocsinh/Desktop/Thong_Tin_Tai_Khoan.txt /home/giaovien/Desktop/Thong_Tin_Tai_Khoan.txt

chown -R hocsinh:hocsinh /home/hocsinh
chown -R giaovien:giaovien /home/giaovien
id hocsinh
id giaovien
test -f /home/hocsinh/Desktop/TrueEdu-Hub.desktop

update-desktop-database /usr/share/applications || true
gtk-update-icon-cache -f /usr/share/icons/Fluent-dark || true
gtk-update-icon-cache -f /usr/share/icons/Fluent || true
chmod -R a+rX /opt/trueedu
chmod -R a+rwX /opt/trueedu/config /opt/trueedu/web-portal /opt/trueedu/demo-kit
EOF
chmod 0755 config/hooks/live/0100-trueedu-setup.hook.chroot

echo "=== [6/6] Building ISO with lb build (gzip) ==="
lb build

ISO_BUILT="$LB_DIR/live-image-amd64.hybrid.iso"
test -s "$ISO_BUILT" || { echo "Expected ISO not found: $ISO_BUILT" >&2; exit 1; }
cp "$ISO_BUILT" "$OUT_DIR/TrueEdu-OS-v1.0-amd64.iso"
(cd "$OUT_DIR" && sha256sum TrueEdu-OS-v1.0-amd64.iso > TrueEdu-OS-v1.0-amd64.iso.sha256)
ls -lh "$OUT_DIR"
cat "$OUT_DIR/TrueEdu-OS-v1.0-amd64.iso.sha256"
