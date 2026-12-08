#!/usr/bin/env bash
set -euo pipefail

# EduOS Deepin Edition ISO Remasterer
# Base OS: Official Deepin OS 23.1 Community (amd64, DDE — Deepin Desktop Environment)
# Method : Download base ISO -> auto-detect squashfs path -> unsquashfs -> inject EduOS Rust binaries,
#          standalone Edu Store (:8090), Bloom wallpapers, .exe MIME handler, DDE Efficient Mode &
#          i3-7100/4GB/1TB HDD tuning -> mksquashfs (zstd) -> xorriso -boot_image any replay.

export DEBIAN_FRONTEND=noninteractive

WORK_DIR="${WORK_DIR:-/work}"
PREBUILT_DIR="$WORK_DIR/iso-builder/prebuilt"
OUT_DIR="$WORK_DIR/iso-builder/out"
BASE_ISO_URL="${DEEPIN_ISO_URL:-https://mirrors.edge.kernel.org/deepin-cd/23.1/amd64/deepin-desktop-community-23.1-amd64.iso}"
BUILD_DIR="/tmp/eduos-deepin-build"
BASE_ISO="$BUILD_DIR/deepin-base.iso"
SQUASH_IN="$BUILD_DIR/filesystem.squashfs.orig"
ROOTFS="$BUILD_DIR/squashfs-root"
SQUASH_OUT="$BUILD_DIR/filesystem.squashfs"
OUT_ISO="$OUT_DIR/EduOS-Deepin-v1.0-amd64.iso"

echo "=== [1/7] Checking prebuilt EduOS Rust binaries ==="
test -x "$PREBUILT_DIR/edu-exe-runner" || { echo "Missing edu-exe-runner" >&2; exit 1; }
test -x "$PREBUILT_DIR/focus-guard" || { echo "Missing focus-guard" >&2; exit 1; }

echo "=== [2/7] Installing ISO remastering tools (squashfs-tools, xorriso, dosfstools, mtools, curl, pillow) ==="
apt-get update
apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    dosfstools \
    mtools \
    rsync \
    squashfs-tools \
    xorriso \
    fonts-dejavu-core \
    python3 \
    python3-pil

rm -rf "$BUILD_DIR"
mkdir -p "$BUILD_DIR" "$OUT_DIR"

echo "=== [3/7] Downloading official Deepin OS 23.1 base ISO ==="
echo "Source: $BASE_ISO_URL"
curl -fL --retry 3 --retry-delay 5 -o "$BASE_ISO" "$BASE_ISO_URL"
ls -lh "$BASE_ISO"

echo "=== [4/7] Detecting and extracting SquashFS from Deepin ISO ==="
ISO_SQUASH_PATH="$(xorriso -indev "$BASE_ISO" -find / -name '*squashfs*' 2>/dev/null | grep -E "filesystem\.squashfs|root\.squashfs" | head -n 1 | tr -d "'")"
if [[ -z "${ISO_SQUASH_PATH}" ]]; then
    echo "Listing ISO /live contents for diagnostics:"
    xorriso -indev "$BASE_ISO" -ls /live 2>/dev/null || true
    echo "ERROR: Could not locate SquashFS inside Deepin ISO!" >&2
    exit 1
fi
echo "Detected ISO SquashFS path: ${ISO_SQUASH_PATH}"
xorriso -osirrox on -indev "$BASE_ISO" -extract "$ISO_SQUASH_PATH" "$SQUASH_IN"
unsquashfs -d "$ROOTFS" "$SQUASH_IN"
rm -f "$SQUASH_IN"

echo "=== [5/7] Injecting EduOS binaries, Edu Store Web (:8090), Bloom branding & i3-7100/4GB/HDD tuning ==="
mkdir -p \
    "$ROOTFS/usr/local/bin" \
    "$ROOTFS/usr/local/share/fonts/google-sans" \
    "$ROOTFS/etc/fonts/conf.d" \
    "$ROOTFS/opt/eduos" \
    "$ROOTFS/etc/systemd/system/multi-user.target.wants" \
    "$ROOTFS/etc/systemd/journald.conf.d" \
    "$ROOTFS/etc/sysctl.d" \
    "$ROOTFS/etc/xdg/autostart" \
    "$ROOTFS/usr/share/applications" \
    "$ROOTFS/usr/share/backgrounds/deepin" \
    "$ROOTFS/usr/share/pixmaps" \
    "$ROOTFS/etc/skel/Desktop" \
    "$ROOTFS/etc/skel/.config" \
    "$ROOTFS/etc/chromium/policies/managed" \
    "$ROOTFS/etc/opt/chrome/policies/managed" \
    "$ROOTFS/etc/firefox/policies"

# System-wide Google Sans + Google Sans Code fonts + fontconfig defaults
cp "$WORK_DIR/edu-store-web/public/fonts/"GoogleSans*.ttf "$ROOTFS/usr/local/share/fonts/google-sans/"
cat > "$ROOTFS/etc/fonts/conf.d/60-eduos-google-sans.conf" <<'EOF'
<?xml version="1.0"?>
<!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd">
<fontconfig>
  <alias>
    <family>sans-serif</family>
    <prefer>
      <family>Google Sans</family>
      <family>Noto Sans</family>
    </prefer>
  </alias>
  <alias>
    <family>monospace</family>
    <prefer>
      <family>Google Sans Code</family>
      <family>DejaVu Sans Mono</family>
    </prefer>
  </alias>
</fontconfig>
EOF

# Rust binaries
cp "$PREBUILT_DIR/edu-exe-runner" "$ROOTFS/usr/local/bin/edu-exe-runner"
cp "$PREBUILT_DIR/focus-guard" "$ROOTFS/usr/local/bin/focus-guard"
chmod 0755 "$ROOTFS/usr/local/bin/edu-exe-runner" "$ROOTFS/usr/local/bin/focus-guard"

# EduOS standalone App Store, configs & scripts (Zero-AI)
rsync -a --exclude '__pycache__' --exclude '.runtime' "$WORK_DIR/edu-store-web" "$ROOTFS/opt/eduos/"
rsync -a "$WORK_DIR/desktop-winlike" "$ROOTFS/opt/eduos/"
rsync -a "$WORK_DIR/desktop-deepin" "$ROOTFS/opt/eduos/"
rsync -a "$WORK_DIR/config" "$ROOTFS/opt/eduos/"
rsync -a --exclude '.demo_runtime' "$WORK_DIR/demo-kit" "$ROOTFS/opt/eduos/"
rsync -a "$WORK_DIR/scripts" "$ROOTFS/opt/eduos/"
chmod +x "$ROOTFS/opt/eduos/desktop-winlike/scripts/"*.sh "$ROOTFS/opt/eduos/desktop-deepin/"*.sh "$ROOTFS/opt/eduos/scripts/run_demo.sh"

# Generate Bloom wallpapers & icons (pure Pillow, no numpy)
python3 "$WORK_DIR/iso-builder/assets/generate_branding.py" --out-dir /tmp/eduos-branding
cp /tmp/eduos-branding/eduos-bloom-light.png "$ROOTFS/usr/share/backgrounds/deepin/eduos-bloom-light.png"
cp /tmp/eduos-branding/eduos-bloom-dark.png "$ROOTFS/usr/share/backgrounds/deepin/eduos-bloom-dark.png"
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

# Edu Store systemd service (0.0.0.0:8090 for both in-VM browser and QEMU hostfwd)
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

# Edu Store & EduCode IDE launchers (supports Deepin Browser / Chromium / Firefox / xdg-open)
cat > "$ROOTFS/usr/local/bin/edu-store-launch" <<'EOF'
#!/usr/bin/env sh
URL="${1:-http://127.0.0.1:8090/}"
if ! curl -fsS "http://127.0.0.1:8090/api/catalog" >/dev/null 2>&1; then
    nohup python3 /opt/eduos/edu-store-web/server.py --host 0.0.0.0 --port 8090 >/dev/null 2>&1 &
    sleep 2
fi
for browser in org.deepin.browser browser chromium firefox xdg-open; do
    if command -v "$browser" >/dev/null 2>&1; then
        exec "$browser" "$URL"
    fi
done
EOF
chmod 0755 "$ROOTFS/usr/local/bin/edu-store-launch"

cat > "$ROOTFS/usr/local/bin/edu-ide-launch" <<'EOF'
#!/usr/bin/env sh
exec /usr/local/bin/edu-store-launch "http://127.0.0.1:8090/desktop#ide"
EOF
chmod 0755 "$ROOTFS/usr/local/bin/edu-ide-launch"

cat > "$ROOTFS/usr/local/bin/eduos-autostart-browser.sh" <<'EOF'
#!/usr/bin/env sh
# Apply Deepin DDE Dark Mode, Google Sans typography, Efficient Dock & Solid opacity (best-effort)
gsettings set com.deepin.dde.appearance standard-font 'Google Sans' 2>/dev/null || true
gsettings set com.deepin.dde.appearance monospace-font 'Google Sans Code' 2>/dev/null || true
gsettings set com.deepin.dde.appearance gtk-theme 'deepin-dark' 2>/dev/null || true
gsettings set com.deepin.dde.dock display-mode 'efficient' 2>/dev/null || true
gsettings set com.deepin.dde.dock position 'bottom' 2>/dev/null || true
gsettings set com.deepin.dde.appearance opacity 1.0 2>/dev/null || true

for _ in $(seq 1 25); do
    if curl -fsS "http://127.0.0.1:8090/api/catalog" >/dev/null 2>&1; then
        break
    fi
    sleep 1
done
exec /usr/local/bin/edu-store-launch "http://127.0.0.1:8090/"
EOF
chmod 0755 "$ROOTFS/usr/local/bin/eduos-autostart-browser.sh"

# Default browser homepage policies (Chromium/Deepin Browser + Firefox)
cat > "$ROOTFS/etc/chromium/policies/managed/eduos-policy.json" <<'EOF'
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
cp "$ROOTFS/etc/chromium/policies/managed/eduos-policy.json" "$ROOTFS/etc/opt/chrome/policies/managed/eduos-policy.json"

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

# Desktop entries & .exe MIME handler
cp "$WORK_DIR/demo-kit/desktop/eduos-exe-handler.desktop" "$ROOTFS/usr/share/applications/eduos-exe-handler.desktop"
cp "$WORK_DIR/demo-kit/desktop/edu-store.desktop" "$ROOTFS/usr/share/applications/edu-store.desktop"
cp "$WORK_DIR/demo-kit/desktop/eduos-focus-guard.desktop" "$ROOTFS/usr/share/applications/eduos-focus-guard.desktop"
cp "$WORK_DIR/demo-kit/desktop/eduos-ide.desktop" "$ROOTFS/usr/share/applications/eduos-ide.desktop"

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
EOF

# Desktop icons in /etc/skel/Desktop
cp "$ROOTFS/usr/share/applications/edu-store.desktop" "$ROOTFS/etc/skel/Desktop/Edu-Store.desktop"
cp "$ROOTFS/usr/share/applications/eduos-ide.desktop" "$ROOTFS/etc/skel/Desktop/EduCode-IDE.desktop"
cp "$ROOTFS/usr/share/applications/eduos-focus-guard.desktop" "$ROOTFS/etc/skel/Desktop/Focus-Guard.desktop"
cp "$WORK_DIR/demo-kit/assets/sample_app/GeoGebra_VN_Setup.exe" "$ROOTFS/etc/skel/Desktop/GeoGebra_VN_Setup.exe"
cat > "$ROOTFS/etc/skel/Desktop/Thong_Tin_EduOS.txt" <<'EOF'
=== EDUOS DEEPIN EDITION (THPT XUAN PHUONG) ===
Nen tang   : Deepin OS 23.1 Community (DDE Dark + Google Sans)
Toi uu cho : Intel Core i3-7100 | 4GB RAM DDR4 | 1TB HDD
Edu Store  : http://127.0.0.1:8090/
EduCode IDE: http://127.0.0.1:8090/desktop#ide
Desktop UI : http://127.0.0.1:8090/desktop
Tai khoan  : Hoc sinh: hocsinh / 123456 | Giao vien: giaovien / EduOS@2026
EOF
chmod 0755 \
    "$ROOTFS/etc/skel/Desktop/Edu-Store.desktop" \
    "$ROOTFS/etc/skel/Desktop/EduCode-IDE.desktop" \
    "$ROOTFS/etc/skel/Desktop/Focus-Guard.desktop"

# Update desktop DB, font cache & create lab accounts in rootfs (best-effort, no apt network needed)
chroot "$ROOTFS" /bin/sh -c '
  fc-cache -f || true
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

echo "=== [6/7] Repacking SquashFS with zstd (fast + low RAM decompression) ==="
mksquashfs "$ROOTFS" "$SQUASH_OUT" -comp zstd -Xcompression-level 3 -b 1M -noappend
rm -rf "$ROOTFS"
ls -lh "$SQUASH_OUT"

echo "=== [7/7] Rebuilding bootable BIOS+UEFI EduOS-Deepin-v1.0-amd64.iso via loop-mount + xorriso -as mkisofs ==="
ISO_MNT="$BUILD_DIR/iso-mnt"
ISO_TREE="$BUILD_DIR/iso-tree"
mkdir -p "$ISO_MNT" "$ISO_TREE"
mount -o loop,ro "$BASE_ISO" "$ISO_MNT"
rsync -a --exclude='filesystem.squashfs' "$ISO_MNT/" "$ISO_TREE/"
umount "$ISO_MNT"
chmod -R u+w "$ISO_TREE"
mkdir -p "$(dirname "$ISO_TREE$ISO_SQUASH_PATH")"
mv "$SQUASH_OUT" "$ISO_TREE$ISO_SQUASH_PATH"
find "$ISO_TREE" -maxdepth 3

dd if="$BASE_ISO" bs=1 count=432 of="$BUILD_DIR/mbr.bin" status=none
rm -f "$BASE_ISO"

BIOS_ARGS=()
if [[ -f "$ISO_TREE/isolinux/isolinux.bin" ]]; then
    BIOS_ARGS=(-isohybrid-mbr "$BUILD_DIR/mbr.bin" -c isolinux/boot.cat -b isolinux/isolinux.bin -no-emul-boot -boot-load-size 4 -boot-info-table)
else
    BIOS_FOUND="$(find "$ISO_TREE" -maxdepth 4 \( -name 'eltorito.img' -o -name 'bios.img' \) | head -n 1 || true)"
    if [[ -n "$BIOS_FOUND" ]]; then
        BIOS_REL="${BIOS_FOUND#"$ISO_TREE/"}"
        mkdir -p "$ISO_TREE/boot"
        BIOS_ARGS=(--grub2-mbr "$BUILD_DIR/mbr.bin" -c boot/boot.cat -b "$BIOS_REL" -no-emul-boot -boot-load-size 4 -boot-info-table --grub2-boot-info)
    fi
fi

EFI_ARGS=()
EFI_FOUND="$(find "$ISO_TREE" -maxdepth 4 \( -name 'efi.img' -o -name 'efiboot.img' \) | head -n 1 || true)"
EFI_REL=""
if [[ -n "$EFI_FOUND" ]]; then
    EFI_REL="${EFI_FOUND#"$ISO_TREE/"}"
elif [[ -d "$ISO_TREE/EFI" ]]; then
    mkdir -p "$ISO_TREE/boot/grub"
    dd if=/dev/zero of="$ISO_TREE/boot/grub/efi.img" bs=1M count=16 status=none
    mkfs.vfat -n EDUOS_EFI "$ISO_TREE/boot/grub/efi.img" >/dev/null
    mcopy -s -i "$ISO_TREE/boot/grub/efi.img" "$ISO_TREE/EFI" ::/
    EFI_REL="boot/grub/efi.img"
fi
if [[ -n "$EFI_REL" ]]; then
    EFI_ARGS=(-eltorito-alt-boot -e "$EFI_REL" -no-emul-boot -isohybrid-gpt-basdat)
fi

xorriso -as mkisofs \
    -iso-level 3 \
    -r -J -joliet-long \
    -V "EDUOS_DEEPIN_V1" \
    "${BIOS_ARGS[@]}" \
    "${EFI_ARGS[@]}" \
    -o "$OUT_ISO" \
    "$ISO_TREE"

rm -rf "$BUILD_DIR"
test -s "$OUT_ISO" || { echo "Expected ISO not found: $OUT_ISO" >&2; exit 1; }
(cd "$OUT_DIR" && sha256sum EduOS-Deepin-v1.0-amd64.iso > EduOS-Deepin-v1.0-amd64.iso.sha256)
# Split into 1800M parts for GitHub Release (2GB per-asset cap)
(cd "$OUT_DIR" && rm -f EduOS-Deepin-v1.0-amd64.iso.part.* && split -b 1800M -d EduOS-Deepin-v1.0-amd64.iso EduOS-Deepin-v1.0-amd64.iso.part.)
ls -lh "$OUT_DIR"
cat "$OUT_DIR/EduOS-Deepin-v1.0-amd64.iso.sha256"
