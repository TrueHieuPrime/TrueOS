#!/usr/bin/env bash
set -euo pipefail

# EduOS Zorin Edition ISO Remasterer
# Base OS: Official Zorin OS 17.3 Core (64-bit, GNOME Shell + Zorin Taskbar + Zorin Menu + Zorin Appearance)
# Method : Download base ISO -> unsquashfs -> inject EduOS Rust binaries, standalone Edu Store (:8090),
#          Bloom branding, Zero-Terminal .exe MIME handler, and i3-7100/4GB/1TB HDD tuning ->
#          mksquashfs (zstd) -> xorriso -boot_image any replay (100% original BIOS+UEFI boot intact).

export DEBIAN_FRONTEND=noninteractive

WORK_DIR="${WORK_DIR:-/work}"
PREBUILT_DIR="$WORK_DIR/iso-builder/prebuilt"
OUT_DIR="$WORK_DIR/iso-builder/out"
BASE_ISO_URL="${ZORIN_ISO_URL:-https://mirrors.edge.kernel.org/zorinos-isos/17/Zorin-OS-17.3-Core-64-bit-r2.iso}"
BUILD_DIR="/tmp/eduos-zorin-build"
BASE_ISO="$BUILD_DIR/zorin-base.iso"
SQUASH_IN="$BUILD_DIR/filesystem.squashfs.orig"
ROOTFS="$BUILD_DIR/squashfs-root"
SQUASH_OUT="$BUILD_DIR/filesystem.squashfs"
OUT_ISO="$OUT_DIR/EduOS-Zorin-v1.0-amd64.iso"

echo "=== [1/7] Checking prebuilt EduOS Rust binaries ==="
test -x "$PREBUILT_DIR/edu-exe-runner" || { echo "Missing edu-exe-runner" >&2; exit 1; }
test -x "$PREBUILT_DIR/focus-guard" || { echo "Missing focus-guard" >&2; exit 1; }

echo "=== [2/7] Installing ISO remastering tools (squashfs-tools, xorriso, curl, pillow, dconf-cli) ==="
apt-get update
apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    rsync \
    squashfs-tools \
    xorriso \
    dconf-cli \
    fonts-dejavu-core \
    python3 \
    python3-pil

rm -rf "$BUILD_DIR"
mkdir -p "$BUILD_DIR" "$OUT_DIR"

echo "=== [3/7] Downloading official Zorin OS 17.3 Core base ISO ==="
echo "Source: $BASE_ISO_URL"
curl -fL --retry 3 --retry-delay 5 -o "$BASE_ISO" "$BASE_ISO_URL"
ls -lh "$BASE_ISO"

echo "=== [4/7] Extracting casper/filesystem.squashfs from Zorin OS ISO ==="
xorriso -osirrox on -indev "$BASE_ISO" -extract /casper/filesystem.squashfs "$SQUASH_IN"
unsquashfs -d "$ROOTFS" "$SQUASH_IN"
rm -f "$SQUASH_IN"

echo "=== [5/7] Injecting EduOS binaries, Edu Store Web (:8090), Bloom branding & i3-7100/4GB/HDD tuning ==="
mkdir -p \
    "$ROOTFS/usr/local/bin" \
    "$ROOTFS/opt/eduos" \
    "$ROOTFS/etc/systemd/system/multi-user.target.wants" \
    "$ROOTFS/etc/systemd/journald.conf.d" \
    "$ROOTFS/etc/sysctl.d" \
    "$ROOTFS/etc/xdg/autostart" \
    "$ROOTFS/usr/share/applications" \
    "$ROOTFS/usr/share/backgrounds" \
    "$ROOTFS/usr/share/pixmaps" \
    "$ROOTFS/etc/skel/Desktop" \
    "$ROOTFS/etc/skel/.config" \
    "$ROOTFS/etc/dconf/profile" \
    "$ROOTFS/etc/dconf/db/local.d" \
    "$ROOTFS/etc/firefox/policies" \
    "$ROOTFS/etc/firefox-esr/policies" \
    "$ROOTFS/etc/brave/policies/managed"

# Rust binaries
cp "$PREBUILT_DIR/edu-exe-runner" "$ROOTFS/usr/local/bin/edu-exe-runner"
cp "$PREBUILT_DIR/focus-guard" "$ROOTFS/usr/local/bin/focus-guard"
chmod 0755 "$ROOTFS/usr/local/bin/edu-exe-runner" "$ROOTFS/usr/local/bin/focus-guard"

# EduOS app store, configs & scripts (Zero-AI)
rsync -a --exclude '__pycache__' --exclude '.runtime' "$WORK_DIR/edu-store-web" "$ROOTFS/opt/eduos/"
rsync -a "$WORK_DIR/desktop-winlike" "$ROOTFS/opt/eduos/"
rsync -a "$WORK_DIR/desktop-zorin" "$ROOTFS/opt/eduos/"
rsync -a "$WORK_DIR/config" "$ROOTFS/opt/eduos/"
rsync -a --exclude '.demo_runtime' "$WORK_DIR/demo-kit" "$ROOTFS/opt/eduos/"
rsync -a "$WORK_DIR/scripts" "$ROOTFS/opt/eduos/"
chmod +x "$ROOTFS/opt/eduos/desktop-winlike/scripts/"*.sh "$ROOTFS/opt/eduos/desktop-zorin/"*.sh "$ROOTFS/opt/eduos/scripts/run_demo.sh"

# Generate Bloom branding wallpapers (pure Pillow, no numpy)
python3 "$WORK_DIR/iso-builder/assets/generate_branding.py" --out-dir /tmp/eduos-branding
cp /tmp/eduos-branding/eduos-bloom-light.png "$ROOTFS/usr/share/backgrounds/"
cp /tmp/eduos-branding/eduos-bloom-dark.png "$ROOTFS/usr/share/backgrounds/"
cp /tmp/eduos-branding/eduos-start.png "$ROOTFS/usr/share/pixmaps/"
cp /tmp/eduos-branding/eduos-avatar.png "$ROOTFS/usr/share/pixmaps/"

# Hardware optimizations for Intel i3-7100 | 4GB RAM | 1TB HDD
cat > "$ROOTFS/etc/sysctl.d/99-eduos-lab-hdd.conf" <<'EOF'
vm.swappiness=15
vm.vfs_cache_pressure=75
vm.dirty_ratio=15
vm.dirty_background_ratio=5
vm.dirty_writeback_centisecs=1500
vm.page-cluster=0
EOF

cat > "$ROOTFS/etc/systemd/journald.conf.d/99-eduos-volatile.conf" <<'EOF'
[Journal]
Storage=volatile
RuntimeMaxUse=32M
RuntimeMaxFileSize=4M
SyncIntervalSec=120s
EOF

cat > "$ROOTFS/etc/systemd/zram-generator.conf" <<'EOF'
[zram0]
zram-size = ram / 2
compression-algorithm = zstd
swap-priority = 100
EOF

cat >> "$ROOTFS/etc/environment" <<'EOF'
WINEDEBUG=-all
MESA_GLSL_CACHE_DISABLE=1
WINE_LARGE_ADDRESS_AWARE=0
EDUOS_LOW_RAM=1
EDUOS_HDD_OPTIMIZED=1
EOF

# Edu Store systemd service (bind 0.0.0.0:8090 so both VM localhost & QEMU hostfwd work)
cat > "$ROOTFS/etc/systemd/system/edu-store.service" <<'EOF'
[Unit]
Description=EduOS Standalone App Store & Desktop Preview Web Service
After=network.target

[Service]
Type=simple
WorkingDirectory=/opt/eduos
ExecStart=/usr/bin/python3 /opt/eduos/edu-store-web/server.py --host 0.0.0.0 --port 8090
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
ln -sf /etc/systemd/system/edu-store.service "$ROOTFS/etc/systemd/system/multi-user.target.wants/edu-store.service"

# Edu Store launcher (detects Brave/Firefox/xdg-open on Zorin OS 17 Core)
cat > "$ROOTFS/usr/local/bin/edu-store-launch" <<'EOF'
#!/usr/bin/env sh
URL="http://127.0.0.1:8090/"
if ! curl -fsS "http://127.0.0.1:8090/api/catalog" >/dev/null 2>&1; then
    nohup python3 /opt/eduos/edu-store-web/server.py --host 0.0.0.0 --port 8090 >/dev/null 2>&1 &
    sleep 2
fi
if command -v brave-browser >/dev/null 2>&1; then
    exec brave-browser --app="$URL"
elif command -v firefox >/dev/null 2>&1; then
    exec firefox "$URL"
else
    exec xdg-open "$URL"
fi
EOF
chmod 0755 "$ROOTFS/usr/local/bin/edu-store-launch"

cat > "$ROOTFS/usr/local/bin/eduos-autostart-browser.sh" <<'EOF'
#!/usr/bin/env sh
for _ in $(seq 1 25); do
    if curl -fsS "http://127.0.0.1:8090/api/catalog" >/dev/null 2>&1; then
        break
    fi
    sleep 1
done
exec /usr/local/bin/edu-store-launch
EOF
chmod 0755 "$ROOTFS/usr/local/bin/eduos-autostart-browser.sh"

# Browser default homepage policies (Brave + Firefox on Zorin OS 17.3 Core)
cat > "$ROOTFS/etc/brave/policies/managed/eduos-policy.json" <<'EOF'
{
  "HomepageLocation": "http://127.0.0.1:8090/",
  "HomepageIsNewTabPage": false,
  "RestoreOnStartup": 4,
  "RestoreOnStartupURLs": ["http://127.0.0.1:8090/"],
  "BookmarkBarEnabled": true,
  "ManagedBookmarks": [
    {"toplevel_name": "EduOS Học Tập"},
    {"name": "Edu Store", "url": "http://127.0.0.1:8090/"},
    {"name": "EduOS Desktop Preview", "url": "http://127.0.0.1:8090/desktop"},
    {"name": "OLM.VN", "url": "https://olm.vn"},
    {"name": "GeoGebra Web", "url": "https://www.geogebra.org/classic"}
  ]
}
EOF

cat > "$ROOTFS/etc/firefox/policies/policies.json" <<'EOF'
{
  "policies": {
    "Homepage": {"URL": "http://127.0.0.1:8090/", "Locked": false, "StartPage": "homepage"},
    "OverrideFirstRunPage": "http://127.0.0.1:8090/",
    "DontCheckDefaultBrowser": true,
    "DisableTelemetry": true
  }
}
EOF
cp "$ROOTFS/etc/firefox/policies/policies.json" "$ROOTFS/etc/firefox-esr/policies/policies.json"

# Desktop applications & .exe MIME handler
cp "$WORK_DIR/demo-kit/desktop/eduos-exe-handler.desktop" "$ROOTFS/usr/share/applications/eduos-exe-handler.desktop"
cp "$WORK_DIR/demo-kit/desktop/edu-store.desktop" "$ROOTFS/usr/share/applications/edu-store.desktop"
cp "$WORK_DIR/demo-kit/desktop/eduos-focus-guard.desktop" "$ROOTFS/usr/share/applications/eduos-focus-guard.desktop"

cat > "$ROOTFS/etc/xdg/mimeapps.list" <<'EOF'
[Default Applications]
application/x-ms-dos-executable=eduos-exe-handler.desktop;
application/x-dosexec=eduos-exe-handler.desktop;
application/x-msdownload=eduos-exe-handler.desktop;
EOF
cp "$ROOTFS/etc/xdg/mimeapps.list" "$ROOTFS/etc/skel/.config/mimeapps.list"

cat > "$ROOTFS/etc/xdg/autostart/eduos-welcome.desktop" <<'EOF'
[Desktop Entry]
Version=1.0
Type=Application
Name=EduOS Edu Store
Comment=Mo kho phan mem Edu Store tu dong khi dang nhap
Exec=/usr/local/bin/eduos-autostart-browser.sh
Terminal=false
X-GNOME-Autostart-Delay=4
EOF

# Desktop icons for live user (/etc/skel/Desktop is copied to live user zorin at boot)
cp "$ROOTFS/usr/share/applications/edu-store.desktop" "$ROOTFS/etc/skel/Desktop/Edu-Store.desktop"
cp "$ROOTFS/usr/share/applications/eduos-focus-guard.desktop" "$ROOTFS/etc/skel/Desktop/Focus-Guard.desktop"
cp "$WORK_DIR/demo-kit/assets/sample_app/GeoGebra_VN_Setup.exe" "$ROOTFS/etc/skel/Desktop/GeoGebra_VN_Setup.exe"
cat > "$ROOTFS/etc/skel/Desktop/Thong_Tin_EduOS.txt" <<'EOF'
=== EDUOS ZORIN EDITION (THPT XUAN PHUONG) ===
Nen tang   : Zorin OS 17.3 Core (GNOME + Zorin Taskbar + Zorin Menu)
Toi uu cho : Intel Core i3-7100 | 4GB RAM DDR4 | 1TB HDD
Edu Store  : http://127.0.0.1:8090/
Desktop UI : http://127.0.0.1:8090/desktop
Tai khoan  : Live user tu dong dang nhap (zorin, sudo khong mat khau)
             Hoc sinh: hocsinh / 123456 | Giao vien: giaovien / EduOS@2026
EOF
chmod 0755 "$ROOTFS/etc/skel/Desktop/"*.desktop

# Zorin OS GNOME dconf defaults: EduOS Bloom wallpaper + crisp low-RAM smoothness
cat > "$ROOTFS/etc/dconf/profile/user" <<'EOF'
user-db:user
system-db:local
EOF

cat > "$ROOTFS/etc/dconf/db/local.d/00-eduos-zorin" <<'EOF'
[org/gnome/desktop/background]
picture-uri='file:///usr/share/backgrounds/eduos-bloom-light.png'
picture-uri-dark='file:///usr/share/backgrounds/eduos-bloom-dark.png'
picture-options='zoom'

[org/gnome/desktop/screensaver]
picture-uri='file:///usr/share/backgrounds/eduos-bloom-light.png'

[org/gnome/desktop/interface]
enable-animations=false
clock-show-date=true
EOF

# Compile dconf database + create lab accounts inside rootfs chroot (best-effort, no apt network needed)
chroot "$ROOTFS" /bin/sh -c '
  dconf update || true
  update-desktop-database /usr/share/applications || true
  if ! id -u hocsinh >/dev/null 2>&1; then
    useradd -m -s /bin/bash -c "Hoc sinh EduOS" -G sudo,audio,video hocsinh || true
    echo "hocsinh:123456" | chpasswd || true
  fi
  if ! id -u giaovien >/dev/null 2>&1; then
    useradd -m -s /bin/bash -c "Giao vien Quan tri EduOS" -G sudo,audio,video giaovien || true
    echo "giaovien:EduOS@2026" | chpasswd || true
  fi
  chmod -R a+rX /opt/eduos
'

echo "=== [6/7] Repacking filesystem.squashfs with zstd (fast + low RAM decompression) ==="
du -sx --block-size=1 "$ROOTFS" | cut -f1 > "$BUILD_DIR/filesystem.size"
mksquashfs "$ROOTFS" "$SQUASH_OUT" -comp zstd -Xcompression-level 3 -b 1M -noappend
rm -rf "$ROOTFS"
ls -lh "$SQUASH_OUT"

echo "=== [7/7] Replaying original Zorin OS BIOS+UEFI boot sectors into EduOS-Zorin-v1.0-amd64.iso ==="
xorriso \
    -indev "$BASE_ISO" \
    -outdev "$OUT_ISO" \
    -boot_image any replay \
    -volid "EDUOS_ZORIN_V1" \
    -update "$SQUASH_OUT" /casper/filesystem.squashfs \
    -update "$BUILD_DIR/filesystem.size" /casper/filesystem.size

rm -rf "$BUILD_DIR"
test -s "$OUT_ISO" || { echo "Expected ISO not found: $OUT_ISO" >&2; exit 1; }
(cd "$OUT_DIR" && sha256sum EduOS-Zorin-v1.0-amd64.iso > EduOS-Zorin-v1.0-amd64.iso.sha256)
# Split into 1800M parts for GitHub Release (2GB per-asset cap)
(cd "$OUT_DIR" && rm -f EduOS-Zorin-v1.0-amd64.iso.part.* && split -b 1800M -d EduOS-Zorin-v1.0-amd64.iso EduOS-Zorin-v1.0-amd64.iso.part.)
ls -lh "$OUT_DIR"
cat "$OUT_DIR/EduOS-Zorin-v1.0-amd64.iso.sha256"
