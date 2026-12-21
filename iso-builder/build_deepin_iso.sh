#!/usr/bin/env bash
set -euo pipefail

# TrueOS v1.0 (Powered by Deepin) Live ISO Remasterer
# Base OS: Official Deepin OS 23.1 Community (amd64, DDE — Deepin Desktop Environment)
# Fixes  :
#   1. Animated Plymouth Loading Screen with transparent TrueOS logo + "TrueOS Powered by Deepin"
#      injected into BOTH rootfs AND live/initrd-6.6 + live/initrd (including script.so).
#   2. Zero Chinese (zh_CN): GRUB, ISOLINUX, /etc/default/locale, locale-gen,
#      fcitx5 (Unikey Vietnamese + English fallback, Sogou removed).
#   3. Zero Black Screen on QEMU/noVNC/VM & Intel HD 630: X11 session forced, KWin XRender
#      compositing disabled, automatic QT_QUICK_BACKEND=software inside VMs, auto-boot timeout.

export DEBIAN_FRONTEND=noninteractive

WORK_DIR="${WORK_DIR:-/work}"
PREBUILT_DIR="$WORK_DIR/iso-builder/prebuilt"
OUT_DIR="$WORK_DIR/iso-builder/out"
BASE_ISO_URL="${DEEPIN_ISO_URL:-https://mirrors.nju.edu.cn/deepin-cd/23.1/amd64/deepin-desktop-community-23.1-amd64.iso}"
BUILD_DIR="/tmp/trueos-deepin-build"
BASE_ISO="$BUILD_DIR/deepin-base.iso"
SQUASH_IN="$BUILD_DIR/filesystem.squashfs.orig"
ROOTFS="$BUILD_DIR/squashfs-root"
SQUASH_OUT="$BUILD_DIR/filesystem.squashfs"
ISO_NAME="TrueOS-v1.0-amd64.iso"
OUT_ISO="$OUT_DIR/$ISO_NAME"

echo "=== [1/8] Checking prebuilt TrueOS Rust binaries ==="
test -x "$PREBUILT_DIR/edu-exe-runner" || { echo "Missing edu-exe-runner" >&2; exit 1; }
test -x "$PREBUILT_DIR/focus-guard" || { echo "Missing focus-guard" >&2; exit 1; }

echo "=== [2/8] Installing ISO remastering tools (squashfs-tools, xorriso, cpio, gzip, pillow) ==="
apt-get update
apt-get install -y --no-install-recommends \
    build-essential \
    ca-certificates \
    cpio \
    curl \
    dosfstools \
    gzip \
    mtools \
    rsync \
    squashfs-tools \
    xorriso \
    xz-utils \
    fonts-dejavu-core \
    python3 \
    python3-pil

rm -rf "$BUILD_DIR"
mkdir -p "$BUILD_DIR" "$OUT_DIR"

echo "=== [3/8] Downloading official Deepin OS 23.1 base ISO ==="
echo "Source: $BASE_ISO_URL"
# A 5.5 GB download over a CI link is unreliable: kernel.org serve over HTTP/2 and a
# mid-transfer stream reset surfaces as curl exit 92 (HTTP/2 framing error), which
# killed a run at 37%. Force HTTP/1.1, allow resume, and retry the whole transfer a
# few times so a single reset cannot abort the remaster.
#
# 2026-12-19: mirrors.edge.kernel.org throttled to ~30 KB/s (a CI remaster hit the
# 60-minute job timeout after downloading only 99 MB of 5289 MiB), so the default
# mirror moved to mirrors.nju.edu.cn (~3.4 MB/s in testing). Upstream also
# republished the 23.1 amd64 ISO in the meantime: every mirror now serves
# 5,546,303,488 bytes instead of the previously pinned 5,559,128,064, so the size
# pin below was updated to the currently published official file. When it drifts
# again, override with DEEPIN_ISO_URL / DEEPIN_ISO_BYTES instead of editing this.
EXPECTED_ISO_BYTES="${DEEPIN_ISO_BYTES:-5546303488}"

download_iso() {
    attempt=1
    while [ "$attempt" -le 5 ]; do
        echo "  download attempt $attempt/5"
        curl -fL \
            --http1.1 \
            --retry 8 --retry-delay 10 --retry-all-errors \
            --connect-timeout 30 \
            --speed-time 120 --speed-limit 1024 \
            --continue-at - \
            --output "$BASE_ISO" \
            "$BASE_ISO_URL" && break
        echo "  download interrupted (curl exit $?); resuming..."
        attempt=$((attempt + 1))
        sleep 10
    done
}

if [ -f "$BASE_ISO" ] && [ "$(stat -c %s "$BASE_ISO" 2>/dev/null || echo 0)" -eq "$EXPECTED_ISO_BYTES" ]; then
    echo "  base ISO already present with expected size"
else
    download_iso
fi

GOT_BYTES="$(stat -c %s "$BASE_ISO" 2>/dev/null || echo 0)"
echo "  downloaded bytes: $GOT_BYTES (expected $EXPECTED_ISO_BYTES)"
if [ "$GOT_BYTES" -ne "$EXPECTED_ISO_BYTES" ]; then
    echo "WARNING: base ISO size mismatch — the remaster may fail" >&2
fi
ls -lh "$BASE_ISO"

echo "=== [4/8] Detecting and extracting SquashFS from Deepin ISO ==="
ISO_SQUASH_PATH="$(xorriso -indev "$BASE_ISO" -find / -name '*squashfs*' 2>/dev/null | grep -E "filesystem\.squashfs|root\.squashfs" | head -n 1 | tr -d "'")"
if [[ -z "${ISO_SQUASH_PATH}" ]]; then
    xorriso -indev "$BASE_ISO" -ls /live 2>/dev/null || true
    echo "ERROR: Could not locate SquashFS inside Deepin ISO!" >&2
    exit 1
fi
echo "Detected ISO SquashFS path: ${ISO_SQUASH_PATH}"
xorriso -osirrox on -indev "$BASE_ISO" -extract "$ISO_SQUASH_PATH" "$SQUASH_IN"
unsquashfs -d "$ROOTFS" "$SQUASH_IN"
rm -f "$SQUASH_IN"

echo "=== [5/8] Injecting TrueOS branding, Google Sans, Store/IDE (:8090), Locale & Graphics fixes ==="
mkdir -p \
    "$ROOTFS/usr/local/bin" \
    "$ROOTFS/usr/local/share/fonts/google-sans" \
    "$ROOTFS/etc/fonts/conf.d" \
    "$ROOTFS/opt/trueos" \
    "$ROOTFS/etc/systemd/system/multi-user.target.wants" \
    "$ROOTFS/etc/systemd/journald.conf.d" \
    "$ROOTFS/etc/sysctl.d" \
    "$ROOTFS/etc/xdg/autostart" \
    "$ROOTFS/etc/profile.d" \
    "$ROOTFS/etc/X11/xorg.conf.d" \
    "$ROOTFS/etc/lightdm/lightdm.conf.d" \
    "$ROOTFS/usr/lib/trueos-installer" \
    "$ROOTFS/etc/plymouth" \
    "$ROOTFS/usr/share/plymouth/themes/trueos" \
    "$ROOTFS/usr/share/applications" \
    "$ROOTFS/usr/share/backgrounds/deepin" \
    "$ROOTFS/usr/share/pixmaps" \
    "$ROOTFS/etc/skel/Desktop" \
    "$ROOTFS/etc/skel/.config/fcitx5" \
    "$ROOTFS/etc/chromium/policies/managed" \
    "$ROOTFS/etc/opt/chrome/policies/managed" \
    "$ROOTFS/etc/firefox/policies"

# Keep /opt/eduos symlink to /opt/trueos for backward compatibility
ln -sfn /opt/trueos "$ROOTFS/opt/eduos"

# Ship the bundled WebKit2 browser. It needs no package installation, which matters
# because Deepin's lastore hook makes `apt-get install` unusable inside the rootfs.
mkdir -p "$ROOTFS/opt/trueos/bin"
if [ -f "$WORK_DIR/iso-builder/assets/trueos-browser.py" ]; then
    cp -f "$WORK_DIR/iso-builder/assets/trueos-browser.py" "$ROOTFS/opt/trueos/bin/trueos-browser.py"
    chmod 0755 "$ROOTFS/opt/trueos/bin/trueos-browser.py"
    echo "  bundled WebKit2 browser -> /opt/trueos/bin/trueos-browser.py"
else
    echo "  WARNING: iso-builder/assets/trueos-browser.py is missing"
fi

# Offline update tooling (idea #35). The verifier ships; the signing key does not.
# Support drops /etc/trueos/update-pubkey.pem on the machine (or reimages with it),
# and until then every package is refused with a clear message.
if [ -f "$WORK_DIR/updates/trueos_update_verify.py" ]; then
    install -D -m 0755 "$WORK_DIR/updates/trueos_update_verify.py" "$ROOTFS/usr/local/bin/trueos-update"
    install -d -m 0755 "$ROOTFS/etc/trueos"
    echo "  bundled offline update tool -> /usr/local/bin/trueos-update"
else
    echo "  WARNING: updates/trueos_update_verify.py is missing"
fi

# Weekly backup reminder (idea #42). A user timer shows one notification when
# the student files have not been copied for two weeks; it never copies anything.
if [ -f "$WORK_DIR/tools/trueos_backup_reminder.py" ]; then
    install -D -m 0755 "$WORK_DIR/tools/trueos_backup_reminder.py" \
        "$ROOTFS/usr/local/bin/trueos-backup-reminder"
    install -d -m 0755 "$ROOTFS/etc/systemd/user"
    cat > "$ROOTFS/etc/systemd/user/trueos-backup-reminder.service" <<'UNIT'
[Unit]
Description=TrueOS — nhắc sao lưu bài học sinh

[Service]
Type=oneshot
ExecStart=/usr/local/bin/trueos-backup-reminder
UNIT
    cat > "$ROOTFS/etc/systemd/user/trueos-backup-reminder.timer" <<'UNIT'
[Unit]
Description=Chạy nhắc sao lưu mỗi sáng thứ Hai

[Timer]
OnCalendar=Mon 08:00
Persistent=true

[Install]
WantedBy=timers.target
UNIT
    install -d -m 0755 "$ROOTFS/etc/systemd/user/timers.target.wants"
    ln -sf /etc/systemd/user/trueos-backup-reminder.timer \
        "$ROOTFS/etc/systemd/user/timers.target.wants/trueos-backup-reminder.timer"
    echo "  bundled backup reminder -> /usr/local/bin/trueos-backup-reminder + systemd user timer"
else
    echo "  WARNING: tools/trueos_backup_reminder.py is missing"
fi

# Machine report collector (idea #43): walk the lab with a USB stick, one file
# per machine, then summarise them in one table.
if [ -f "$WORK_DIR/tools/trueos_report.py" ]; then
    install -D -m 0755 "$WORK_DIR/tools/trueos_report.py" "$ROOTFS/usr/local/bin/trueos-report"
    echo "  bundled report collector -> /usr/local/bin/trueos-report"
else
    echo "  WARNING: tools/trueos_report.py is missing"
fi

# 5.1 System-wide Google Sans + Google Sans Code fonts
cp "$WORK_DIR/edu-store-web/public/fonts/"GoogleSans*.ttf "$ROOTFS/usr/local/share/fonts/google-sans/"
cat > "$ROOTFS/etc/fonts/conf.d/60-trueos-google-sans.conf" <<'EOF'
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

# 5.2 Rust binaries — build inside this Debian 12 container so they link
# against glibc 2.36, the same generation as Deepin 23.1. The workflow's host
# binaries are built on ubuntu-latest (glibc 2.39) and are only used for the
# runner-side tests/self-check; they must not be shipped into the ISO.
if [ ! -x /root/.cargo/bin/cargo ]; then
    echo "--- [5.2] Installing Rust toolchain (container glibc 2.36) ---"
    curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs \
        | sh -s -- -y --profile minimal --default-toolchain stable
fi
/root/.cargo/bin/cargo build --release --workspace \
    --manifest-path "$WORK_DIR/Cargo.toml" \
    --target-dir /tmp/trueos-cargo-target
cp /tmp/trueos-cargo-target/release/edu-exe-runner "$ROOTFS/usr/local/bin/edu-exe-runner"
cp /tmp/trueos-cargo-target/release/focus-guard "$ROOTFS/usr/local/bin/focus-guard"
chmod 0755 "$ROOTFS/usr/local/bin/edu-exe-runner" "$ROOTFS/usr/local/bin/focus-guard"

# Verify the prebuilt Rust binaries against the actual Deepin userland. This
# catches "built against a newer glibc than the ISO" at build time instead of
# on a student's machine.
for _bin in focus-guard edu-exe-runner; do
    if ! chroot "$ROOTFS" "/usr/local/bin/$_bin" --help >"$BUILD_DIR/${_bin}-rootfs.log" 2>&1; then
        echo "ERROR: $_bin failed to run inside the Deepin rootfs" >&2
        cat "$BUILD_DIR/${_bin}-rootfs.log" >&2
        exit 1
    fi
    echo "  verified $_bin runs inside the Deepin rootfs"
done

# 5.3 TrueOS standalone App Store, IDE, Desktop Preview & configs
rsync -a --exclude '__pycache__' --exclude '.runtime' "$WORK_DIR/edu-store-web" "$ROOTFS/opt/trueos/"
rsync -a "$WORK_DIR/desktop-winlike" "$ROOTFS/opt/trueos/"
rsync -a "$WORK_DIR/desktop-deepin" "$ROOTFS/opt/trueos/"
rsync -a "$WORK_DIR/config" "$ROOTFS/opt/trueos/"
rsync -a --exclude '.demo_runtime' "$WORK_DIR/demo-kit" "$ROOTFS/opt/trueos/"
rsync -a "$WORK_DIR/scripts" "$ROOTFS/opt/trueos/"
chmod +x "$ROOTFS/opt/trueos/desktop-winlike/scripts/"*.sh "$ROOTFS/opt/trueos/desktop-deepin/"*.sh "$ROOTFS/opt/trueos/scripts/run_demo.sh"

# 5.4 Generate TrueOS wallpapers, icons, boot splash & animated Plymouth theme
BRAND_OUT="$BUILD_DIR/trueos-branding"
python3 "$WORK_DIR/iso-builder/assets/generate_branding.py" --out-dir "$BRAND_OUT"
cp "$BRAND_OUT/trueos-bloom-light.png" "$ROOTFS/usr/share/backgrounds/deepin/trueos-bloom-light.png"
cp "$BRAND_OUT/trueos-bloom-dark.png" "$ROOTFS/usr/share/backgrounds/deepin/trueos-bloom-dark.png"
# Override Deepin default desktop wallpaper symlink if present.
# These paths are often dangling symlinks in Deepin 23.1, so unlink before writing.
if [ -d "$ROOTFS/usr/share/wallpapers/deepin" ]; then
    for _wp in "$ROOTFS/usr/share/wallpapers/deepin/desktop.jpg" "$ROOTFS/usr/share/wallpapers/deepin/desktop.png"; do
        [ -L "$_wp" ] && rm -f "$_wp"
    done
    cp -f "$BRAND_OUT/trueos-bloom-dark.png" "$ROOTFS/usr/share/wallpapers/deepin/desktop.jpg" || true
    cp -f "$BRAND_OUT/trueos-bloom-dark.png" "$ROOTFS/usr/share/wallpapers/deepin/desktop.png" || true
fi

# 5.4b TrueOS default wallpaper (real photo asset) — overrides every Deepin default path
TRUEOS_WP_JPG="$WORK_DIR/iso-builder/assets/trueos-default-wallpaper.jpg"
TRUEOS_WP_PNG="$WORK_DIR/iso-builder/assets/trueos-default-wallpaper.png"

# Deepin 23.1 ships several background paths as *dangling* symlinks. `cp` refuses to
# write through a broken symlink ("not writing through dangling symlink"), and under
# `set -e` that aborted the whole ISO build. Remove the target first, then copy.
sanitize_dest() {
    _d="$1"
    if [ -L "$_d" ]; then
        rm -f "$_d"
    fi
    mkdir -p "$(dirname "$_d")"
}

install_wallpaper() {
    _src="$1"; _dst="$2"
    [ -f "$_src" ] || return 0
    sanitize_dest "$_dst"
    # A wallpaper must never abort the whole ISO build.
    if cp -f "$_src" "$_dst"; then
        echo "  wallpaper -> ${_dst#$ROOTFS}"
    else
        echo "  WARNING: could not install wallpaper to ${_dst#$ROOTFS} (continuing)"
    fi
    return 0
}

if [ -f "$TRUEOS_WP_JPG" ]; then
    install_wallpaper "$TRUEOS_WP_JPG" "$ROOTFS/usr/share/backgrounds/deepin/desktop.jpg"
    install_wallpaper "$TRUEOS_WP_JPG" "$ROOTFS/usr/share/backgrounds/default_background.jpg"
    install_wallpaper "$TRUEOS_WP_JPG" "$ROOTFS/usr/share/wallpapers/deepin/desktop.jpg"
    install_wallpaper "$TRUEOS_WP_JPG" "$ROOTFS/usr/share/backgrounds/deepin/trueos-default.jpg"
    install_wallpaper "$TRUEOS_WP_JPG" "$ROOTFS/usr/share/pixmaps/trueos-default-wallpaper.jpg"
fi
if [ -f "$TRUEOS_WP_PNG" ]; then
    install_wallpaper "$TRUEOS_WP_PNG" "$ROOTFS/usr/share/backgrounds/deepin/trueos-default.png"
    install_wallpaper "$TRUEOS_WP_PNG" "$ROOTFS/usr/share/wallpapers/deepin/desktop.png"
fi
# Ship the wallpaper into the web store public dir too (Web Preview parity)
if [ -f "$TRUEOS_WP_JPG" ] && [ -d "$ROOTFS/opt/trueos/edu-store-web/public" ]; then
    install_wallpaper "$TRUEOS_WP_JPG" "$ROOTFS/opt/trueos/edu-store-web/public/trueos-wallpaper.jpg"
fi
cp "$BRAND_OUT/trueos-start.png" "$ROOTFS/usr/share/pixmaps/trueos-start.png"
cp "$BRAND_OUT/trueos-avatar.png" "$ROOTFS/usr/share/pixmaps/trueos-avatar.png"

# Install animated Plymouth theme ("TrueOS Powered by Deepin")
cp -a "$BRAND_OUT/plymouth/"* "$ROOTFS/usr/share/plymouth/themes/trueos/"
if [ -d "$ROOTFS/usr/share/plymouth/themes/deepin-logo" ]; then
    cp "$BRAND_OUT/plymouth/logo.png" "$ROOTFS/usr/share/plymouth/themes/deepin-logo/logo.png" || true
fi
cat > "$ROOTFS/etc/plymouth/plymouthd.conf" <<'EOF'
[Daemon]
Theme=trueos
ShowDelay=0
DeviceTimeout=8
EOF
ln -sfn /usr/share/plymouth/themes/trueos/trueos.plymouth "$ROOTFS/etc/alternatives/default.plymouth"

# 5.5 OS Branding (preserve ID=deepin & VERSION_CODENAME for APT compatibility)
if [ -f "$ROOTFS/etc/os-release" ]; then
    sed -i 's/^PRETTY_NAME=.*/PRETTY_NAME="TrueOS 1.0 (Powered by Deepin)"/' "$ROOTFS/etc/os-release"
    sed -i 's/^NAME=.*/NAME="TrueOS"/' "$ROOTFS/etc/os-release"
fi
if [ -f "$ROOTFS/usr/lib/os-release" ]; then
    sed -i 's/^PRETTY_NAME=.*/PRETTY_NAME="TrueOS 1.0 (Powered by Deepin)"/' "$ROOTFS/usr/lib/os-release"
    sed -i 's/^NAME=.*/NAME="TrueOS"/' "$ROOTFS/usr/lib/os-release"
fi

# 5.5b Build provenance (idea #28).
# Support needs to know which ISO a school machine is running; the health page
# shows this file. The commit comes from the CI environment, with a local git
# fallback for manual builds.
# The remaster runs inside a bare debian:bookworm container: no GITHUB_SHA and
# no git binary. The mounted checkout still has .git/HEAD, so read it directly.
_read_git_commit() {
    local root="$1" head="$1/.git/HEAD" ref value=""
    [ -f "$head" ] || return 0
    ref="$(head -n 1 "$head" 2>/dev/null || true)"
    case "$ref" in
        "ref: "*)
            ref="${ref#ref: }"
            if [ -f "$root/.git/$ref" ]; then
                value="$(head -n 1 "$root/.git/$ref" 2>/dev/null || true)"
            elif [ -f "$root/.git/packed-refs" ]; then
                value="$(awk -v r="$ref" '$2 == r { print $1; exit }' "$root/.git/packed-refs" 2>/dev/null || true)"
            fi
            ;;
        *)
            value="$ref"
            ;;
    esac
    printf '%s' "${value:0:12}"
}

_BUILD_COMMIT="${GITHUB_SHA:-}"
if [ -z "$_BUILD_COMMIT" ] && command -v git >/dev/null 2>&1; then
    _BUILD_COMMIT="$(git -C "$WORK_DIR" rev-parse HEAD 2>/dev/null || true)"
fi
if [ -z "$_BUILD_COMMIT" ]; then
    # /work is the mounted checkout in CI (docker run has cwd=/), and WORK_DIR
    # is where a local user points the build.
    _BUILD_COMMIT="$(_read_git_commit "$WORK_DIR")"
fi
_BUILD_COMMIT="${_BUILD_COMMIT:0:12}"
mkdir -p "$ROOTFS/etc"
{
    echo "build_commit=${_BUILD_COMMIT:-unknown}"
    echo "build_date=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    echo "build_channel=${TRUEOS_CHANNEL:-stable}"
} > "$ROOTFS/etc/trueos-build-info"

# 5.6 Eliminate Chinese (zh_CN) -> Lock default locale to Vietnamese + English fallback
if [ -f "$ROOTFS/etc/locale.gen" ]; then
    sed -i 's/^zh_CN/# zh_CN/g' "$ROOTFS/etc/locale.gen"
    sed -i 's/^# *vi_VN\.UTF-8 UTF-8/vi_VN.UTF-8 UTF-8/g' "$ROOTFS/etc/locale.gen"
    sed -i 's/^# *en_US\.UTF-8 UTF-8/en_US.UTF-8 UTF-8/g' "$ROOTFS/etc/locale.gen"
fi
grep -q "^vi_VN.UTF-8 UTF-8" "$ROOTFS/etc/locale.gen" 2>/dev/null || echo "vi_VN.UTF-8 UTF-8" >> "$ROOTFS/etc/locale.gen"
grep -q "^en_US.UTF-8 UTF-8" "$ROOTFS/etc/locale.gen" 2>/dev/null || echo "en_US.UTF-8 UTF-8" >> "$ROOTFS/etc/locale.gen"

# In Deepin these two paths are symlinked to each other (locale.conf -> default/locale
# on some builds, default/locale -> locale.conf on others). Writing through either one
# and then removing the other leaves a dangling link, and the next cp dies under set -e.
# Unlink BOTH first, then write two independent real files.
rm -f "$ROOTFS/etc/locale.conf" "$ROOTFS/etc/default/locale"
mkdir -p "$ROOTFS/etc/default"
cat > "$ROOTFS/etc/default/locale" <<'EOF'
LANG=vi_VN.UTF-8
LANGUAGE=vi_VN:vi:en_US:en
LC_ALL=vi_VN.UTF-8
EOF
cat > "$ROOTFS/etc/locale.conf" <<'EOF'
LANG=vi_VN.UTF-8
LANGUAGE=vi_VN:vi:en_US:en
LC_ALL=vi_VN.UTF-8
EOF
echo "  wrote real /etc/default/locale and /etc/locale.conf (symlinks removed)"

cat > "$ROOTFS/etc/profile.d/trueos-locale.sh" <<'EOF'
export LANG=vi_VN.UTF-8
export LANGUAGE=vi_VN:vi:en_US:en
EOF
chmod 0644 "$ROOTFS/etc/profile.d/trueos-locale.sh"
echo "Asia/Ho_Chi_Minh" > "$ROOTFS/etc/timezone"
ln -sfn /usr/share/zoneinfo/Asia/Ho_Chi_Minh "$ROOTFS/etc/localtime"

# TrueOS owns the disk installer. Remove the inherited Deepin installer UI and
# configuration rather than presenting a misleading trueos.installer=1 entry.
rm -rf \
    "$ROOTFS/etc/deepin-installer" \
    "$ROOTFS/etc/deepin-installer.conf" \
    "$ROOTFS/usr/share/deepin-installer" \
    "$ROOTFS/usr/share/doc/deepin-installer" \
    "$ROOTFS/usr/share/doc/deepin-installer-timezones"
# -delete cannot remove a non-empty directory (doc dirs, icon theme dirs), so
# prune and remove recursively instead.
find "$ROOTFS/etc" "$ROOTFS/usr/share" \
    -iname '*deepin-installer*' -prune -exec rm -rf {} + 2>/dev/null || true

# Remove Sogou Chinese IME autostart, Chinese manual shortcuts, and any stale EduOS
# branding left in the Deepin skel (the base image carries Edu-Store.desktop,
# EduCode-IDE.desktop, Thong_Tin_EduOS.txt and a deepin-manual link).
rm -f \
    "$ROOTFS/etc/xdg/autostart/"*sogou* \
    "$ROOTFS/etc/xdg/autostart/"*deepin-installer* \
    "$ROOTFS/usr/share/applications/"*sogou* \
    "$ROOTFS/usr/share/applications/deepin-manual.desktop" \
    "$ROOTFS/usr/share/applications/"*deepin-installer* \
    "$ROOTFS/etc/skel/Desktop/"*deepin* \
    "$ROOTFS/etc/skel/Desktop/"*uos* \
    "$ROOTFS/etc/skel/Desktop/"*EduOS* \
    "$ROOTFS/etc/skel/Desktop/"Edu-Store.desktop \
    "$ROOTFS/etc/skel/Desktop/"EduCode-IDE.desktop \
    "$ROOTFS/etc/skel/Desktop/Thong_Tin_EduOS.txt" \
    "$ROOTFS/usr/share/applications/"edu-store.desktop \
    "$ROOTFS/usr/share/applications/"eduos-*.desktop \
    "$ROOTFS/usr/share/pixmaps/"eduos-*.png \
    "$ROOTFS/usr/share/backgrounds/deepin/"eduos-bloom-*.png || true

# ---------------------------------------------------------------------------
# 5.4 Debloat (idea #45): drop the inherited Deepin applications a school lab
# never opens. The list is explicit — no "remove everything not in a list"
# heuristics — every removal is guarded, and the build stops if an essential
# desktop binary disappears. TRUEOS_NO_DEBLOAT=1 skips the whole step.
# ---------------------------------------------------------------------------
TRUEOS_NO_DEBLOAT="${TRUEOS_NO_DEBLOAT:-0}"
# Every name below was checked against the real /var/lib/dpkg/status of the
# Deepin 23.1 image (tests/fixtures/deepin-231-packages.tsv). Groups are listed
# dependents-first so dpkg can remove them cleanly.
# deepin-home is intentionally NOT removed: deepin-default-settings depends on it,
# and the dependency test in tests/test_debloat.py caught exactly that.
DEBLOAT_APPS="deepin-voice-note deepin-album deepin-deb-installer deepin-camera deepin-picker deepin-ocr deepin-face dde-manual-content"
# Entertainment for a school lab: two games, the music and the movie player.
# deepin-draw, deepin-screen-recorder, deepin-calculator, deepin-system-monitor,
# deepin-image-viewer and deepin-compressor stay — teachers use those in class.
DEBLOAT_ENTERTAINMENT="deepin-music deepin-movie com.deepin.gomoku com.deepin.lianliankan"
# Deepin's own OS installer (its launchers were already deleted earlier in the build).
DEBLOAT_INSTALLER="deepin-installer"
# Sogou Chinese input method leftovers. TrueOS types Vietnamese through fcitx5 + Unikey.
DEBLOAT_SOGOU="com.sogou.ime.ng.fcitx5.deepin sogou-ime-ng-cpis-dict-keyboard-multilingual-pcen sogou-ime-ng-cpis-dict-keyboard-chs-pcpy sogou-ime-ng-cpis-dict-keyboard-chs-pcwb sogou-ime-ng-cpis-dict-handwriting-common sogou-ime-ng-cpis-dict-handwriting-chinese sogou-ime-ng-cpis-dict-handwriting-chinese-dict sogou-ime-ng-cpis-user-default-profile sogou-ime-ng cpis-base"
# Deepin App Store, its daemon and Deepin ID / cloud sync account plumbing.
# TrueOS Store replaces the store; a school lab does not sign in to Deepin accounts.
DEBLOAT_STORE="deepin-app-store deepin-app-store-runtime deepin-home-appstore-daemon deepin-sync-daemon deepin-deepinid-client dcc-deepinid-plugin"
# Introductions, cooperation/chat, AI assistant, PDF reader (and pandoc only it used),
# device/disk/font managers, logs, feedback, upgrade manager, downloader, manual.
DEBLOAT_EXTRAS="dde-introduction dde-cooperation uos-ai deepin-reader pandoc deepin-log-viewer deepin-font-manager deepin-devicemanager deepin-diskmanager deepin-feedback deepin-upgrade-manager deepin-boot-kit org.deepin.downloader deepin-manual fcitx5-pinyin-gui seetaface-models"
# Chromium engines that only the removed App Store / Deepin ID / reader / AI used.
# Verified by transitive dependency analysis: no kept or critical package needs them.
DEBLOAT_WEBENGINE="libqt6webenginewidgets6 libqt6webenginecore6-bin libqt6webenginecore6 libqt6webengine6-data libqt5webenginewidgets5 libqt5webenginecore5 libqt5webengine-data"
# Meta packages that listed the removed apps as hard dependencies.
DEBLOAT_META="deepin-desktop-environment-extras deepin-desktop-environment-core"
DEBLOAT_PKGS="$DEBLOAT_APPS $DEBLOAT_ENTERTAINMENT $DEBLOAT_INSTALLER $DEBLOAT_SOGOU $DEBLOAT_STORE $DEBLOAT_EXTRAS $DEBLOAT_WEBENGINE $DEBLOAT_META"
DEBLOAT_CRITICAL="dde-desktop dde-daemon lastore-daemon dde-control-center dde-launchpad dde-session dde-session-shell dde-session-ui dde-file-manager deepin-kwin-x11 deepin-kwin-wayland startdde deepin-terminal deepin-editor dde-appearance dde-api dde-shell dde-tray-loader dde-widgets dde-polkit-agent deepin-authenticate dde-account-faces"

if [ "$TRUEOS_NO_DEBLOAT" != "1" ]; then
    _debloat_before=$(du -sm "$ROOTFS" 2>/dev/null | cut -f1)
    _debloat_removed=""
    for _pkg in $DEBLOAT_PKGS; do
        case " $DEBLOAT_CRITICAL " in
            *" $_pkg "*)
                echo "  debloat: giữ lại $_pkg (nằm trong danh sách thiết yếu)"
                continue
                ;;
        esac
        if ! chroot "$ROOTFS" dpkg-query -W -f='${Status}' "$_pkg" 2>/dev/null | grep -q "install ok installed"; then
            continue
        fi
        echo "  debloat: gỡ $_pkg"
        if ! chroot "$ROOTFS" env DEBIAN_FRONTEND=noninteractive dpkg --purge --force-all "$_pkg" >/dev/null 2>&1; then
            # lastore's dpkg hooks can refuse; fall back to deleting the payload
            # dpkg knows about, which is what a remaster needs anyway.
            echo "  debloat: dpkg từ chối $_pkg, xoá tệp trực tiếp"
            chroot "$ROOTFS" dpkg -L "$_pkg" 2>/dev/null | while IFS= read -r _entry; do
                case "$_entry" in
                    /|/etc|/usr|/usr/bin|/usr/lib|/usr/share|/var|/opt) continue ;;
                esac
                rm -rf "$ROOTFS$_entry" 2>/dev/null || true
            done
        fi
        _debloat_removed="$_debloat_removed $_pkg"
    done
    # Launchers and menu entries left behind by a half-removed package.
    for _pat in game-center cloud-print cloud-scan contacts deepin-face deb-installer voice-note deepin-album deepin-ocr uengine sogou app-store appstore gomoku lianliankan deepin-music deepin-movie deepin-reader uos-ai deepin-intro; do
        rm -f "$ROOTFS/usr/share/applications/"*"$_pat"*.desktop 2>/dev/null || true
    done
    # Stale user configuration from apps the image no longer ships (found by the
    # post-debloat audit): deepin-default-settings' launcher layout still named
    # removed apps, and Sogou's config directory survived the package purge.
    # dde-first-run.desktop is NOT touched: its binary belongs to
    # deepin-default-settings, which stays installed.
    rm -rf "$ROOTFS/etc/skel/.config/SogouPY"
    if [ -f "$WORK_DIR/iso-builder/assets/clean_launcher_arrangement.py" ] && \
       [ -f "$ROOTFS/etc/skel/.config/deepin/dde-launchpad/item-arrangement.ini" ]; then
        python3 "$WORK_DIR/iso-builder/assets/clean_launcher_arrangement.py" \
            "$ROOTFS/etc/skel/.config/deepin/dde-launchpad/item-arrangement.ini"
    fi
    _debloat_after=$(du -sm "$ROOTFS" 2>/dev/null | cut -f1)
    echo "  debloat: xong (${_debloat_before} MB -> ${_debloat_after} MB); đã gỡ:${_debloat_removed:- không có gói nào}"
    # Refuse to ship a desktop whose shell went missing. Binaries and packages
    # are checked separately because dde-desktop/dde-dock are packages here, not
    # /usr/bin entries.
    for _bin in startdde deepin-terminal deepin-editor; do
        if [ ! -x "$ROOTFS/usr/bin/$_bin" ] && [ ! -x "$ROOTFS/usr/sbin/$_bin" ]; then
            echo "  ERROR: $_bin biến mất sau khi debloat — dừng build" >&2
            exit 1
        fi
    done
    for _pkg in $DEBLOAT_CRITICAL; do
        if ! chroot "$ROOTFS" dpkg-query -W -f='${Status}' "$_pkg" 2>/dev/null | grep -q "install ok installed"; then
            echo "  ERROR: gói thiết yếu $_pkg biến mất sau khi debloat — dừng build" >&2
            exit 1
        fi
    done
else
    echo "  debloat: bỏ qua (TRUEOS_NO_DEBLOAT=1)"
fi

cat > "$ROOTFS/etc/skel/.config/fcitx5/profile" <<'EOF'
[Groups/0]
Name=TrueOS
Default Layout=us
DefaultIM=unikey

[Groups/0/Items/0]
Name=keyboard-us
Layout=

[Groups/0/Items/1]
Name=unikey
Layout=

[GroupOrder]
0=TrueOS
EOF

# 5.7 Fix Black Screen in QEMU/noVNC/VirtualBox & optimize KWin on Intel HD 630
cat > "$ROOTFS/etc/xdg/kwinrc" <<'EOF'
[Compositing]
Backend=OpenGL
Enabled=true
GLCore=false
OpenGLIsUnsafe=false
WindowsBlockCompositing=true

[Plugins]
blurEnabled=false
kwin4_effect_blurEnabled=false
EOF
rm -f "$ROOTFS/etc/skel/.config/kwinrc"
cp "$ROOTFS/etc/xdg/kwinrc" "$ROOTFS/etc/skel/.config/kwinrc"

# Compositing policy wrapper: shadows / translucency / rounded corners on real
# hardware, but keep the virtual GPU path off in VMs (that was the black-screen
# bug). Written into the user's kwinrc before dde-session starts kwin.
cat > "$ROOTFS/usr/local/bin/trueos-session" <<'EOF'
#!/bin/sh
# TrueOS session entry: installer mode is explicit and never inferred from a
# normal live boot. Do not autostart the student desktop in installer mode.
if grep -qw 'trueos.installer=1' /proc/cmdline 2>/dev/null; then
    exec /usr/local/sbin/trueos-installer
fi
KWINRC="$HOME/.config/kwinrc"
if grep -qiE 'QEMU|Bochs|VirtualBox|VMware|KVM' /sys/class/dmi/id/sys_vendor /sys/class/dmi/id/product_name 2>/dev/null; then
    export KWIN_COMPOSE=N
    [ -f "$KWINRC" ] && sed -i 's/^Enabled=.*/Enabled=false/' "$KWINRC" 2>/dev/null
else
    unset KWIN_COMPOSE
    [ -f "$KWINRC" ] && sed -i 's/^Enabled=.*/Enabled=true/' "$KWINRC" 2>/dev/null
fi
exec /usr/bin/dde-session "$@"
EOF
chmod 0755 "$ROOTFS/usr/local/bin/trueos-session"

# Installer-only GTK wizard/backend. The session wrapper dispatches here only
# when the dedicated boot entry carries trueos.installer=1.
install -m 0755 "$WORK_DIR/installer-ui/trueos_installer.py" "$ROOTFS/usr/lib/trueos-installer/trueos_installer.py"
install -m 0755 "$WORK_DIR/installer-ui/trueos_installer_helper.py" "$ROOTFS/usr/lib/trueos-installer/trueos_installer_helper.py"
install -m 0644 "$WORK_DIR/installer-ui/installer_ui_logic.py" "$ROOTFS/usr/lib/trueos-installer/installer_ui_logic.py"
install -m 0644 "$WORK_DIR/installer-ui/trueos-installer.css" "$ROOTFS/usr/lib/trueos-installer/trueos-installer.css"
install -m 0755 "$WORK_DIR/installer-ui/trueos-installer-launch" "$ROOTFS/usr/local/sbin/trueos-installer"

for _xs in "$ROOTFS"/usr/share/xsessions/*.desktop; do
    [ -f "$_xs" ] || continue
    sed -i 's|^Exec=.*|Exec=/usr/local/bin/trueos-session|' "$_xs"
    sed -i 's|^TryExec=.*|TryExec=/usr/local/bin/trueos-session|' "$_xs"
done

# Disable X11 screen blanking / DPMS black screen
cat > "$ROOTFS/etc/X11/xorg.conf.d/90-trueos-nodpms.conf" <<'EOF'
Section "ServerFlags"
    Option "BlankTime" "0"
    Option "StandbyTime" "0"
    Option "SuspendTime" "0"
    Option "OffTime" "0"
    Option "DPMS" "false"
EndSection
EOF

# Detect X11 session name in /usr/share/xsessions (force X11 over Wayland/Treeland in VMs)
XSESSION_NAME="deepin"
if [ -d "$ROOTFS/usr/share/xsessions" ]; then
    DETECTED_XS="$(find "$ROOTFS/usr/share/xsessions" -maxdepth 1 -name '*.desktop' | sort | head -n 1)"
    if [ -n "$DETECTED_XS" ]; then
        XSESSION_NAME="$(basename "$DETECTED_XS" .desktop)"
    fi
fi
echo "Detected X11 session for LightDM: $XSESSION_NAME"

cat > "$ROOTFS/etc/lightdm/lightdm.conf.d/99-trueos-live.conf" <<EOF
[Seat:*]
user-session=$XSESSION_NAME
# autologin-user is the line that actually logs in. Without it LightDM just shows
# the greeter forever, which is why a live boot used to stop at the password prompt
# even though autologin-user-timeout was already 0.
autologin-user=trueos-live
autologin-user-timeout=0
autologin-session=$XSESSION_NAME
xserver-command=X -s 0 -dpms
EOF

# Mark the account as autologin-capable (lightdm checks group membership on Debian).
cat > "$ROOTFS/etc/lightdm/lightdm.conf.d/50-trueos-autologin.conf" <<'EOF'
[Seat:*]
autologin-guest=false
autologin-user=trueos-live
autologin-user-timeout=0
EOF

# Automatic software Qt Quick rendering inside QEMU/VirtualBox/VMware to prevent QML OpenGL black screen
cat > "$ROOTFS/etc/profile.d/trueos-gfx-safe.sh" <<'EOF'
# Compositing stays on for real GPUs; VMs fall back to software Qt Quick.
unset KWIN_COMPOSE
export KWIN_DIRECT_GL=0
export QSG_RENDER_LOOP=basic
if [ -r /sys/class/dmi/id/sys_vendor ] || [ -r /sys/class/dmi/id/product_name ]; then
    _DMI="$(cat /sys/class/dmi/id/sys_vendor /sys/class/dmi/id/product_name 2>/dev/null || true)"
    case "$_DMI" in
        *QEMU*|*Bochs*|*VirtualBox*|*innotek*|*VMware*|*KVM*)
            export KWIN_COMPOSE=N
            export QT_QUICK_BACKEND=software
            export LIBGL_ALWAYS_SOFTWARE=1
            ;;
    esac
fi
EOF
chmod 0644 "$ROOTFS/etc/profile.d/trueos-gfx-safe.sh"

# LightDM greeter wrapper hook for VM software rendering
if [ -f "$ROOTFS/etc/lightdm/lightdm-deepin-greeter.conf" ] || [ -d "$ROOTFS/etc/deepin" ]; then
    mkdir -p "$ROOTFS/etc/systemd/system/lightdm.service.d"
    cat > "$ROOTFS/etc/systemd/system/lightdm.service.d/99-trueos-vm-gfx.conf" <<'EOF'
[Service]
Environment="KWIN_COMPOSE=N"
Environment="QSG_RENDER_LOOP=basic"
Environment="QT_QUICK_BACKEND=software"
EOF
fi

# 5.8 Hardware optimizations for Intel i3-7100 | 4GB RAM | 1TB HDD
cat > "$ROOTFS/etc/sysctl.d/99-trueos-lab-hdd.conf" <<'EOF'
vm.swappiness=15
vm.vfs_cache_pressure=75
vm.dirty_ratio=15
vm.dirty_background_ratio=5
vm.dirty_writeback_centisecs=1500
vm.page-cluster=0
EOF

cat > "$ROOTFS/etc/systemd/journald.conf.d/99-trueos-volatile.conf" <<'EOF'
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
LANG=vi_VN.UTF-8
LANGUAGE=vi_VN:vi:en_US:en
WINEDEBUG=-all
MESA_GLSL_CACHE_DISABLE=1
WINE_LARGE_ADDRESS_AWARE=0
QSG_RENDER_LOOP=basic
EDUOS_LOW_RAM=1
TRUEOS_LOW_RAM=1
TRUEOS_HDD_OPTIMIZED=1
EOF

# 5.9 TrueOS Store & Desktop Web Service (:8090)
cat > "$ROOTFS/etc/systemd/system/trueos-store.service" <<'EOF'
[Unit]
Description=TrueOS Standalone App Store, TrueCode IDE & Desktop Web Service
After=network.target

[Service]
Type=simple
# The store is a local desktop component: it never needs LAN access and must not
# run as root. `trueos` is created below; the IDE executes student code, so it is
# deliberately confined to an unprivileged account.
User=trueos
Group=trueos
WorkingDirectory=/opt/trueos
ExecStart=/usr/bin/python3 /opt/trueos/edu-store-web/server.py --host 127.0.0.1 --port 8090
Restart=always
RestartSec=3
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes
ProtectClock=yes
ProtectHostname=yes
ProtectProc=invisible
ProcSubset=pid
PrivateDevices=yes
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6
RestrictNamespaces=yes
RestrictRealtime=yes
RestrictSUIDSGID=yes
LockPersonality=yes
SystemCallArchitectures=native
CapabilityBoundingSet=
AmbientCapabilities=
# The service must answer on loopback; it never needs Internet egress.
IPAddressAllow=localhost
IPAddressDeny=any
UMask=0027
ReadWritePaths=/opt/trueos/edu-store-web/.runtime

[Install]
WantedBy=multi-user.target
EOF
ln -sf /etc/systemd/system/trueos-store.service "$ROOTFS/etc/systemd/system/multi-user.target.wants/trueos-store.service"

# 5.9b Install-completeness check.
# The installer writes /etc/trueos-install-complete only after the offline copy,
# the boot-readiness gate and the usability checks have all passed. If the file
# is missing on a normal boot, the disk was left half-installed: say so on the
# console and in the journal instead of letting the user believe the machine is
# healthy. Live media never has the marker, so the script skips /run/live.
cat > "$ROOTFS/usr/local/bin/trueos-install-check" <<'EOF'
#!/bin/sh
[ -d /run/live ] && exit 0
[ -e /etc/trueos-install-complete ] && exit 0
echo "TrueOS: ban cai dat tren o nay CHUA hoan tat (thieu /etc/trueos-install-complete)." > /dev/console 2>/dev/null || true
echo "TrueOS: hay chay lai trinh cai dat truoc khi dung may." > /dev/console 2>/dev/null || true
logger -t trueos-install "missing /etc/trueos-install-complete; installation did not finish"
install -d -m 0755 /var/lib/trueos
date -u +%Y-%m-%dT%H:%M:%SZ > /var/lib/trueos/install-incomplete
exit 0
EOF
chmod 0755 "$ROOTFS/usr/local/bin/trueos-install-check"

cat > "$ROOTFS/etc/systemd/system/trueos-install-check.service" <<'EOF'
[Unit]
Description=TrueOS install completeness check
DefaultDependencies=no
After=local-fs.target
Before=display-manager.service
ConditionPathExists=!/etc/trueos-install-complete

[Service]
Type=oneshot
ExecStart=/usr/local/bin/trueos-install-check
RemainAfterExit=yes

[Install]
WantedBy=multi-user.target
EOF
ln -sf /etc/systemd/system/trueos-install-check.service "$ROOTFS/etc/systemd/system/multi-user.target.wants/trueos-install-check.service"

# Native TrueOS installer backend. Socket/service are token-gated and are not
# enabled in normal live mode; the installer session dispatch starts them only
# after the user selected an Install TrueOS boot entry.
cat > "$ROOTFS/etc/systemd/system/trueos-installer.socket" <<'EOF'
[Unit]
Description=TrueOS Installer privileged socket
ConditionKernelCommandLine=trueos.installer=1

[Socket]
ListenStream=/run/trueos-installer.sock
SocketUser=root
SocketGroup=trueos-installer
SocketMode=0660

[Install]
WantedBy=sockets.target
EOF
cat > "$ROOTFS/etc/systemd/system/trueos-installer.service" <<'EOF'
[Unit]
Description=TrueOS Installer privileged backend
Requires=trueos-installer.socket
After=trueos-installer.socket local-fs.target
ConditionKernelCommandLine=trueos.installer=1

[Service]
Type=simple
ExecStart=/usr/bin/python3 /usr/lib/trueos-installer/trueos_installer_helper.py --socket-activated
User=root
Group=root
NoNewPrivileges=no
PrivateTmp=yes
ProtectSystem=full
ProtectHome=read-only
ReadWritePaths=/mnt /run /tmp
RestrictAddressFamilies=AF_UNIX
UMask=0077

[Install]
WantedBy=multi-user.target
EOF
mkdir -p "$ROOTFS/etc/systemd/system/sockets.target.wants"
ln -sfn /etc/systemd/system/trueos-installer.socket "$ROOTFS/etc/systemd/system/sockets.target.wants/trueos-installer.socket"

# Samba is enabled by default in the Deepin base image but TrueOS does not use
# it. Mask smbd/nmbd/winbind so a classroom LAN does not expose ports 445/139
# unnecessarily. Unmask only if file sharing is actually required.
for _svc in smbd nmbd winbind samba-ad-dc; do
    rm -f "$ROOTFS/etc/systemd/system/multi-user.target.wants/$_svc.service"
    ln -sfn /dev/null "$ROOTFS/etc/systemd/system/$_svc.service"
done

cat > "$ROOTFS/usr/local/bin/edu-store-launch" <<'EOF'
#!/usr/bin/env sh
URL="${1:-http://127.0.0.1:8090/}"
# The store is a systemd service (trueos-store.service) running as the dedicated
# `trueos` user. Never start a second copy as the desktop user: the runtime dir
# is intentionally not writable by hocsinh/giaovien.
for _try in 1 2 3 4 5 6; do
    curl -fsS "http://127.0.0.1:8090/api/catalog" >/dev/null 2>&1 && break
    sleep 1
done

# Prefer the browser shipped on the image; it needs no installed package.
if [ -f /opt/trueos/bin/trueos-browser.py ] && command -v python3 >/dev/null 2>&1; then
    exec python3 /opt/trueos/bin/trueos-browser.py "$URL"
fi

BROWSERS="org.deepin.browser deepin-browser chromium chromium-browser google-chrome
firefox firefox-esr epiphany epiphany-browser midori netsurf xdg-open"
for browser in $BROWSERS; do
    if command -v "$browser" >/dev/null 2>&1; then
        exec "$browser" "$URL"
    fi
done

MSG="Khong mo duoc trinh duyet tren TrueOS."
echo "$MSG" >&2
if command -v notify-send >/dev/null 2>&1; then
    notify-send "TrueOS Store" "$MSG" 2>/dev/null || true
elif command -v zenity >/dev/null 2>&1; then
    zenity --error --text="$MSG" 2>/dev/null || true
fi
exit 1
EOF
chmod 0755 "$ROOTFS/usr/local/bin/edu-store-launch"
ln -sfn /usr/local/bin/edu-store-launch "$ROOTFS/usr/local/bin/trueos-store-launch"

cat > "$ROOTFS/usr/local/bin/edu-ide-launch" <<'EOF'
#!/usr/bin/env sh
exec /usr/local/bin/edu-store-launch "http://127.0.0.1:8090/desktop#ide"
EOF
chmod 0755 "$ROOTFS/usr/local/bin/edu-ide-launch"
ln -sfn /usr/local/bin/edu-ide-launch "$ROOTFS/usr/local/bin/trueos-ide-launch"

cat > "$ROOTFS/usr/local/bin/trueos-browser" <<'EOF'
#!/usr/bin/env sh
# TrueOS Web Browser.
#
# The Deepin 23.1 base image ships libwebkit2gtk-4.1 + python3-gi but NO browser
# package, and `apt-get install` inside the rootfs cannot work because Deepin's
# `lastore` hook breaks `apt-get update` (no package has a candidate). So the
# primary path is our own WebKit2 browser, which needs no installation at all.
#
# Order matters: the bundled WebKit2 browser first, then any package-installed
# browser (in case a future build succeeds in installing one), then xdg-open.
URL="${1:-http://127.0.0.1:8090/}"

# Make sure the local TrueOS store is answering before we hand the URL over.
# The store is a systemd service (trueos-store.service) running as the dedicated
# `trueos` user. Never start a second copy as the desktop user: the runtime dir
# is intentionally not writable by hocsinh/giaovien.
for _try in 1 2 3 4 5 6; do
    curl -fsS "http://127.0.0.1:8090/api/catalog" >/dev/null 2>&1 && break
    sleep 1
done

# 1. Bundled WebKit2 browser (shipped with the image, needs no installation).
WEBKIT_BROWSER="/opt/trueos/bin/trueos-browser.py"
if [ -f "$WEBKIT_BROWSER" ] && command -v python3 >/dev/null 2>&1; then
    exec python3 "$WEBKIT_BROWSER" "$URL"
fi

# 2. Any real browser that a package may have provided.
BROWSERS="org.deepin.browser deepin-browser chromium chromium-browser google-chrome
firefox firefox-esr epiphany epiphany-browser midori netsurf"
for browser in $BROWSERS; do
    if command -v "$browser" >/dev/null 2>&1; then
        exec "$browser" "$URL"
    fi
done

# 3. Last resort: let xdg-open pick something, if it is configured.
if command -v xdg-open >/dev/null 2>&1; then
    exec xdg-open "$URL"
fi

MSG="Khong mo duoc trinh duyet tren TrueOS (thieu WebKit2). Lien he quan tri vien."
echo "$MSG" >&2
if command -v notify-send >/dev/null 2>&1; then
    notify-send "TrueOS" "$MSG" 2>/dev/null || true
elif command -v zenity >/dev/null 2>&1; then
    zenity --error --text="$MSG" 2>/dev/null || true
fi
exit 1
EOF
chmod 0755 "$ROOTFS/usr/local/bin/trueos-browser"

cat > "$ROOTFS/usr/local/bin/trueos-calculator" <<'EOF'
#!/usr/bin/env sh
# TrueOS Scientific Calculator — prefer native calculators, fall back to the web app.
for calc in qalculate-gtk galculator deepin-calculator gnome-calculator kcalc; do
    if command -v "$calc" >/dev/null 2>&1; then
        exec "$calc"
    fi
done
for app in /usr/bin/deepin-calculator /usr/lib/deepin-calculator/deepin-calculator; do
    if [ -x "$app" ]; then
        exec "$app"
    fi
done
# Last resort: open the TrueOS desktop preview in a browser window.
exec /usr/local/bin/trueos-browser "http://127.0.0.1:8090/desktop#calc"
EOF
chmod 0755 "$ROOTFS/usr/local/bin/trueos-calculator"

cat > "$ROOTFS/usr/local/bin/trueos-autostart-browser.sh" <<'EOF'
#!/usr/bin/env sh
if grep -qw 'trueos.installer=1' /proc/cmdline 2>/dev/null; then exit 0; fi
xset s off -dpms 2>/dev/null || true
gsettings set com.deepin.dde.appearance standard-font 'Google Sans' 2>/dev/null || true
gsettings set com.deepin.dde.appearance monospace-font 'Google Sans Code' 2>/dev/null || true
gsettings set com.deepin.dde.appearance gtk-theme 'deepin-dark' 2>/dev/null || true
gsettings set com.deepin.dde.dock display-mode 'efficient' 2>/dev/null || true
gsettings set com.deepin.dde.dock position 'bottom' 2>/dev/null || true
gsettings set com.deepin.dde.appearance opacity 1.0 2>/dev/null || true
gsettings set com.deepin.wrap.gnome.desktop.background picture-uri 'file:///usr/share/backgrounds/deepin/trueos-default.png' 2>/dev/null || true

# DDE 23 keeps its wallpaper in the Appearance1 service, not only in gsettings.
# Wait for the session bus + Appearance1 to actually appear (the autostart hook can
# run before dde-daemon is ready), then set the wallpaper with well-formed object
# paths only — an earlier draft built "/Set" and "//com/..." which can never work.
WALLPAPER_URI='file:///usr/share/backgrounds/deepin/desktop.jpg'
for _ in $(seq 1 30); do
    if dbus-send --session --print-reply --dest=org.freedesktop.DBus /org/freedesktop/DBus \
            org.freedesktop.DBus.NameHasOwner string:org.deepin.dde.Appearance1 2>/dev/null \
            | grep -q 'boolean true'; then
        break
    fi
    sleep 1
done

set_wallpaper() {
    _svc="$1"; _path="$2"
    dbus-send --session --print-reply --dest="$_svc" "$_path" "$_svc.Set" \
        string:background string:"$WALLPAPER_URI" >/dev/null 2>&1 || return 1

    # Newer DDE builds also accept an explicit list-of-URIs property.
    dbus-send --session --print-reply --dest="$_svc" "$_path" "$_svc.Set" \
        string:background-uris string:"['$WALLPAPER_URI']" >/dev/null 2>&1 || true
    return 0
}

set_wallpaper org.deepin.dde.Appearance1 /org/deepin/dde/Appearance1 || \
set_wallpaper com.deepin.daemon.Appearance /com/deepin/daemon/Appearance || true

# Seed the user's dconf too, for the next login on systems where Appearance1 lags.
gsettings set com.deepin.dde.appearance background-uris "['$WALLPAPER_URI']" 2>/dev/null || true

for _ in $(seq 1 25); do
    if curl -fsS "http://127.0.0.1:8090/api/catalog" >/dev/null 2>&1; then
        break
    fi
    sleep 1
done
exec /usr/local/bin/edu-store-launch "http://127.0.0.1:8090/"
EOF
chmod 0755 "$ROOTFS/usr/local/bin/trueos-autostart-browser.sh"

# Browser policies
cat > "$ROOTFS/etc/chromium/policies/managed/trueos-policy.json" <<'EOF'
{
  "HomepageLocation": "http://127.0.0.1:8090/",
  "HomepageIsNewTabPage": false,
  "RestoreOnStartup": 4,
  "RestoreOnStartupURLs": ["http://127.0.0.1:8090/"],
  "BookmarkBarEnabled": true,
  "ManagedBookmarks": [
    {"toplevel_name": "TrueOS Học Tập"},
    {"name": "TrueOS Store", "url": "http://127.0.0.1:8090/"},
    {"name": "TrueCode IDE", "url": "http://127.0.0.1:8090/desktop#ide"},
    {"name": "TrueOS Desktop", "url": "http://127.0.0.1:8090/desktop"},
    {"name": "OLM.VN", "url": "https://olm.vn"},
    {"name": "GeoGebra Web", "url": "https://www.geogebra.org/classic"}
  ]
}
EOF
cp "$ROOTFS/etc/chromium/policies/managed/trueos-policy.json" "$ROOTFS/etc/opt/chrome/policies/managed/trueos-policy.json"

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
cp "$WORK_DIR/demo-kit/desktop/trueos-browser.desktop" "$ROOTFS/usr/share/applications/trueos-browser.desktop"
cp "$WORK_DIR/demo-kit/desktop/trueos-calculator.desktop" "$ROOTFS/usr/share/applications/trueos-calculator.desktop"
cp "$WORK_DIR/demo-kit/desktop/trueos-study.desktop" "$ROOTFS/usr/share/applications/trueos-study.desktop"
cp "$WORK_DIR/demo-kit/desktop/trueos-vscode.desktop" "$ROOTFS/usr/share/applications/vscode.desktop"

cat > "$ROOTFS/etc/xdg/mimeapps.list" <<'EOF'
[Default Applications]
application/x-ms-dos-executable=eduos-exe-handler.desktop;
application/x-dosexec=eduos-exe-handler.desktop;
application/x-msdownload=eduos-exe-handler.desktop;
text/x-python=vscode.desktop;
text/x-csrc=vscode.desktop;
text/x-c++src=vscode.desktop;
text/x-java=vscode.desktop;
text/x-shellscript=vscode.desktop;
text/html=vscode.desktop;
text/css=vscode.desktop;
text/javascript=vscode.desktop;
application/json=vscode.desktop;
application/xml=vscode.desktop;
EOF
rm -f "$ROOTFS/etc/skel/.config/mimeapps.list"
cp "$ROOTFS/etc/xdg/mimeapps.list" "$ROOTFS/etc/skel/.config/mimeapps.list"

cat > "$ROOTFS/etc/xdg/autostart/trueos-welcome.desktop" <<'EOF'
[Desktop Entry]
Version=1.0
Type=Application
Name=TrueOS Store
Comment=Mo kho phan mem TrueOS Store tu dong khi dang nhap
Exec=/usr/local/bin/trueos-autostart-browser.sh
Terminal=false
EOF

# Desktop icons in /etc/skel/Desktop
# Deepin's skel Desktop entries are plain files, but a stale symlink would still
# make `cp` fail under set -e, so clear each target first.
skel_copy() {
    rm -f "$2"
    cp -f "$1" "$2"
}
skel_copy "$ROOTFS/usr/share/applications/edu-store.desktop"          "$ROOTFS/etc/skel/Desktop/TrueOS-Store.desktop"
skel_copy "$ROOTFS/usr/share/applications/eduos-ide.desktop"          "$ROOTFS/etc/skel/Desktop/TrueCode-IDE.desktop"
skel_copy "$ROOTFS/usr/share/applications/eduos-focus-guard.desktop"  "$ROOTFS/etc/skel/Desktop/Focus-Guard.desktop"
skel_copy "$ROOTFS/usr/share/applications/trueos-browser.desktop"     "$ROOTFS/etc/skel/Desktop/Trinh_Duyet_Web.desktop"
skel_copy "$ROOTFS/usr/share/applications/trueos-calculator.desktop"  "$ROOTFS/etc/skel/Desktop/May_Tinh_Khoa_Hoc.desktop"
skel_copy "$ROOTFS/usr/share/applications/trueos-study.desktop"       "$ROOTFS/etc/skel/Desktop/So_Tay_Cong_Thuc.desktop"
skel_copy "$ROOTFS/usr/share/applications/vscode.desktop"             "$ROOTFS/etc/skel/Desktop/VS-Code-IDE.desktop"
rm -f "$ROOTFS/etc/skel/Desktop/GeoGebra_VN_Setup.exe"
# DDE fits only 10 desktop icons above the dock at 1024x768 (the 11th row hides
# behind it). Demo files therefore live in the home folder, not on the desktop.
cat > "$ROOTFS/etc/skel/Thong_Tin_TrueOS.txt" <<'EOF'
=== TRUEOS v1.0 — POWERED BY DEEPIN ===
Nen tang     : Deepin OS 23.1 Community (DDE Dark + Google Sans)
Toi uu cho   : Intel Core i3-7100 | 4GB RAM DDR4 | 1TB HDD
TrueOS Store : http://127.0.0.1:8090/
TrueCode IDE : http://127.0.0.1:8090/desktop#ide
Desktop UI   : http://127.0.0.1:8090/desktop
Tai khoan    : Hoc sinh tu dong dang nhap; mat khau quan tri tao ngau nhien moi build, luu root-only
EOF
chmod 0755 \
    "$ROOTFS/etc/skel/Desktop/TrueOS-Store.desktop" \
    "$ROOTFS/etc/skel/Desktop/TrueCode-IDE.desktop" \
    "$ROOTFS/etc/skel/Desktop/Focus-Guard.desktop" \
    "$ROOTFS/etc/skel/Desktop/Trinh_Duyet_Web.desktop" \
    "$ROOTFS/etc/skel/Desktop/So_Tay_Cong_Thuc.desktop" \
    "$ROOTFS/etc/skel/Desktop/VS-Code-IDE.desktop" \
    "$ROOTFS/etc/skel/Desktop/May_Tinh_Khoa_Hoc.desktop"

# Extra study-tool shortcuts. Defined here, invoked AFTER section 5.10 installs the
# packages — otherwise /usr/share/applications/*.desktop does not exist yet and every
# icon would be skipped silently.
link_if_present() {
    _src="$1"; _dst="$2"
    if [ -f "$ROOTFS$_src" ]; then
        cp -f "$ROOTFS$_src" "$ROOTFS/etc/skel/Desktop/$_dst"
        chmod 0755 "$ROOTFS/etc/skel/Desktop/$_dst"
        echo "  + desktop icon: $_dst"
    else
        echo "  - skipped (missing $_src)"
    fi
}

# 5.10 Preinstall a real web browser + study tools inside the rootfs.
# The Deepin 23.1 base image ships no browser at all, so without this step every
# "Open Browser" launcher would be dead. Failures are non-fatal so the ISO still
# builds when a mirror is unreachable.
echo "--- [5.10] Installing TrueOS browser & study tools into rootfs ---"
if [ -x "$ROOTFS/usr/bin/apt-get" ]; then
    mkdir -p "$ROOTFS/proc" "$ROOTFS/sys" "$ROOTFS/dev/pts"
    mount -t proc proc "$ROOTFS/proc" 2>/dev/null || true
    mount -t sysfs sys "$ROOTFS/sys" 2>/dev/null || true
    mount -t devpts devpts "$ROOTFS/dev/pts" 2>/dev/null || true

    # Never leave the rootfs with live mounts if anything below aborts the script.
    cleanup_rootfs_mounts() {
        umount -lf "$ROOTFS/dev/pts" 2>/dev/null || true
        umount -lf "$ROOTFS/sys" 2>/dev/null || true
        umount -lf "$ROOTFS/proc" 2>/dev/null || true
    }
    trap cleanup_rootfs_mounts EXIT

    # Give the chroot temporary DNS so apt can resolve the Deepin mirror.
    # /etc/resolv.conf is frequently a dangling symlink in Deepin, and plain `>`
    # would follow it; unlink first. The original is restored below.
    if [ -e "$ROOTFS/etc/resolv.conf" ] || [ -L "$ROOTFS/etc/resolv.conf" ]; then
        cp -a "$ROOTFS/etc/resolv.conf" "$BUILD_DIR/resolv.conf.orig" 2>/dev/null || true
    fi
    rm -f "$ROOTFS/etc/resolv.conf"
    if [ -f /etc/resolv.conf ]; then
        cat /etc/resolv.conf > "$ROOTFS/etc/resolv.conf"
    else
        printf 'nameserver 1.1.1.1\nnameserver 8.8.8.8\n' > "$ROOTFS/etc/resolv.conf"
    fi

    chroot "$ROOTFS" /bin/sh -c '
      set +e
      apt-get update -qq

      # Pick whichever browser package this Deepin snapshot actually provides.
      BROWSER_PKGS=""
      for pkg in chromium firefox firefox-esr epiphany-browser org.deepin.browser; do
        if apt-cache show "$pkg" >/dev/null 2>&1; then
          BROWSER_PKGS="$BROWSER_PKGS $pkg"
        fi
      done
      if [ -n "$BROWSER_PKGS" ]; then
        echo "Installing browser packages:$BROWSER_PKGS"
        apt-get install -y --no-install-recommends $BROWSER_PKGS
      else
        echo "WARNING: no browser package found in the Deepin repo"
      fi

      # Study tools: scientific calculator, periodic table, editor/compiler stack,
      # plus the xdg/desktop helpers the launchers and icon indexing rely on.
      TOOL_PKGS=""
      # smartmontools gives the installer its SMART disk-health warning (#24);
      # without it that line honestly reports "không kiểm tra được".
      for pkg in qalculate-gtk galculator gperiodic geany g++ python3-tk gtk2-engines-pixbuf xdg-utils desktop-file-utils smartmontools; do
        if apt-cache show "$pkg" >/dev/null 2>&1; then
          TOOL_PKGS="$TOOL_PKGS $pkg"
        fi
      done
      if [ -n "$TOOL_PKGS" ]; then
        echo "Installing study tools:$TOOL_PKGS"
        apt-get install -y --no-install-recommends $TOOL_PKGS
      fi

      # thonny is optional (large); install only if the repo carries it.
      if apt-cache show thonny >/dev/null 2>&1; then
        apt-get install -y --no-install-recommends thonny || true
      fi

      apt-get clean
      rm -rf /var/lib/apt/lists/* /var/cache/apt/archives/*.deb
      exit 0
    ' || echo "WARNING: in-rootfs package installation had errors (continuing)"

    cleanup_rootfs_mounts
    trap - EXIT

    # Restore the image's own resolver so the live system does not carry the CI DNS.
    if [ -f "$BUILD_DIR/resolv.conf.orig" ]; then
        rm -f "$ROOTFS/etc/resolv.conf"
        cp -a "$BUILD_DIR/resolv.conf.orig" "$ROOTFS/etc/resolv.conf" 2>/dev/null || true
    fi
    echo "--- [5.10] Browser/tool installation finished ---"
else
    echo "WARNING: apt-get missing inside rootfs; skipping browser preinstall"
fi

# ---------------------------------------------------------------------------
# 5.10b Guarantee a working browser WITHOUT relying on apt.
#
# Verified inside a live boot of this very image:
#   - libwebkit2gtk-4.1.so.0.16.5 IS present
#   - gi 3.48.2 + Gtk-3.0 typelib ARE present and importable
#   - the WebKit2-4.1.typelib is the ONLY missing piece
#   - apt cannot supply it: Deepin's lastore hook breaks apt-get update, so no
#     package has an install candidate (this is why the earlier build produced an
#     ISO 10 MB SMALLER than the base).
#
# So fetch just the typelib package straight from the Debian pool and drop the
# .typelib in place. That turns /opt/trueos/.../trueos-browser.py into a working
# browser with no package manager involvement at all.
# ---------------------------------------------------------------------------
echo "--- [5.10b] Ensuring WebKit2 typelib for the built-in browser ---"
WEBKIT_GIR_DIR="$ROOTFS/usr/lib/x86_64-linux-gnu/girepository-1.0"
if [ -d "$WEBKIT_GIR_DIR" ] && [ ! -f "$WEBKIT_GIR_DIR/WebKit2-4.1.typelib" ]; then
    mkdir -p "$ROOTFS/tmp/wk"
    WEBKIT_OK=0
    POOL="http://deb.debian.org/debian/pool/main/w/webkit2gtk"

    # The typelib MUST match the webkit release already in the image or the browser
    # fails to link. A live boot reported libwebkit2gtk-4.1-0 2.46.3-1, so prefer the
    # 2.46 series and only fall back to anything else if it is absent.
    WEBKIT_SERIES="2.46"

    GIR_LIST="$ROOTFS/tmp/wk/list.html"
    if curl -fsSL --retry 2 --http1.1 -o "$GIR_LIST" "$POOL/" 2>/dev/null; then
        GIR_CANDIDATES="$(grep -oE "gir1\.2-webkit2-4\.1_${WEBKIT_SERIES}[0-9.]*-[0-9~a-z+.]+_amd64\.deb" "$GIR_LIST" \
            | sort -u -V | tac)"
        if [ -z "$GIR_CANDIDATES" ]; then
            echo "    no ${WEBKIT_SERIES} build listed; falling back to any bookworm build"
            GIR_CANDIDATES="$(grep -oE 'gir1\.2-webkit2-4\.1_2\.50\.[0-9]+-1~deb12u[0-9]+_amd64\.deb' "$GIR_LIST" | sort -u -V | tac)"
        fi
    else
        GIR_CANDIDATES=""
    fi
    if [ -z "$GIR_CANDIDATES" ]; then
        GIR_CANDIDATES="gir1.2-webkit2-4.1_2.46.1-2~bpo12+1_amd64.deb gir1.2-webkit2-4.1_2.50.6-1~deb12u2_amd64.deb"
    fi

    for GIR_DEB in $GIR_CANDIDATES; do
        echo "    trying $GIR_DEB"
        if curl -fsSL --retry 2 --retry-delay 3 --http1.1 -o "$ROOTFS/tmp/wk/gir.deb" "$POOL/$GIR_DEB"; then
            echo "    downloaded $(stat -c %s "$ROOTFS/tmp/wk/gir.deb") bytes"
            rm -rf "$ROOTFS/tmp/wk/x"
            mkdir -p "$ROOTFS/tmp/wk/x"
            if dpkg-deb -x "$ROOTFS/tmp/wk/gir.deb" "$ROOTFS/tmp/wk/x" 2>/dev/null; then
                FOUND_TL="$(find "$ROOTFS/tmp/wk/x" -name 'WebKit2-4.1.typelib' | head -n 1)"
                if [ -n "$FOUND_TL" ]; then
                    cp -f "$FOUND_TL" "$WEBKIT_GIR_DIR/WebKit2-4.1.typelib"
                    echo "    installed WebKit2-4.1.typelib ($(stat -c %s "$WEBKIT_GIR_DIR/WebKit2-4.1.typelib") bytes)"
                    WEBKIT_OK=1
                    break
                fi
            fi
        fi
    done
    rm -rf "$ROOTFS/tmp/wk"
    if [ "$WEBKIT_OK" -ne 1 ]; then
        echo "    WARNING: could not fetch WebKit2-4.1.typelib; the built-in browser will"
        echo "             report a clear error at runtime instead of failing silently."
    fi
else
    echo "    WebKit2-4.1.typelib already present (or girepository dir missing) — nothing to do"
fi

# WebKit2 also needs these typelibs, and neither ships in this image. A live boot
# showed the exact import error: "Typelib file for namespace Soup, version 3.0 not
# found". libsoup-3.0.so itself IS present, only the .typelib is missing.
echo "--- [5.10c] Ensuring WebKit2 dependency typelibs (Soup-3.0, JavaScriptCore-4.1) ---"
gir_fetch_typelib() {
    _name="$1"      # e.g. Soup-3.0
    _pkg="$2"       # e.g. gir1.2-soup-3.0
    _pool="$3"      # pool path e.g. http://deb.debian.org/debian/pool/main/libs/libsoup3
    _series="${4:-}" # optional version prefix that must match the image ABI, e.g. 2.46
    _dir="$ROOTFS/usr/lib/x86_64-linux-gnu/girepository-1.0"
    [ -f "$_dir/$_name.typelib" ] && { echo "    $_name.typelib already present"; return 0; }
    mkdir -p "$ROOTFS/tmp/gf"
    _list="$ROOTFS/tmp/gf/list.html"
    if ! curl -fsSL --retry 2 --http1.1 -o "$_list" "$_pool/" 2>/dev/null; then
        echo "    WARNING: cannot list $_pool"
        rm -rf "$ROOTFS/tmp/gf"
        return 1
    fi
    # Prefer builds from the exact upstream series the image already ships.
    if [ -n "$_series" ]; then
        _cands="$(grep -oE "${_pkg}_${_series}[0-9.]*-[0-9~a-z+.]+_amd64\.deb" "$_list" | sort -u -V | tac)"
    else
        _cands=""
    fi
    if [ -z "$_cands" ]; then
        _cands="$(grep -oE "${_pkg}_[0-9][0-9A-Za-z.+~-]*_amd64\.deb" "$_list" | grep -E 'deb12|_2\.|deb12u' | sort -u -V | tac)"
    fi
    [ -z "$_cands" ] && _cands="$(grep -oE "${_pkg}_[0-9][0-9A-Za-z.+~-]*_amd64\.deb" "$_list" | sort -u -V | tac)"
    for _deb in $_cands; do
        if curl -fsSL --retry 2 --http1.1 -o "$ROOTFS/tmp/gf/pkg.deb" "$_pool/$_deb"; then
            rm -rf "$ROOTFS/tmp/gf/x"; mkdir -p "$ROOTFS/tmp/gf/x"
            if dpkg-deb -x "$ROOTFS/tmp/gf/pkg.deb" "$ROOTFS/tmp/gf/x" 2>/dev/null; then
                _tl="$(find "$ROOTFS/tmp/gf/x" -name "$_name.typelib" | head -n 1)"
                if [ -n "$_tl" ]; then
                    cp -f "$_tl" "$_dir/$_name.typelib"
                    echo "    installed $_name.typelib ($(stat -c %s "$_dir/$_name.typelib") bytes) from $_deb"
                    rm -rf "$ROOTFS/tmp/gf"
                    return 0
                fi
            fi
        fi
    done
    rm -rf "$ROOTFS/tmp/gf"
    echo "    WARNING: could not install $_name.typelib"
    return 1
}

gir_fetch_typelib "Soup-3.0"            "gir1.2-soup-3.0"              "http://deb.debian.org/debian/pool/main/libs/libsoup3" || true
# JavaScriptCore must match the same upstream release as libwebkit2gtk (2.46.x).
gir_fetch_typelib "JavaScriptCore-4.1"  "gir1.2-javascriptcoregtk-4.1" "http://deb.debian.org/debian/pool/main/w/webkit2gtk" "2.46" || true

# Study-tool desktop icons — now that 5.10 has installed (or failed to install) the apps.
echo "--- Placing study-tool desktop icons (only for installed apps) ---"
link_if_present /usr/share/applications/gperiodic.desktop          Gperiodic.desktop
link_if_present /usr/share/applications/geany.desktop              Geany.desktop
link_if_present /usr/share/applications/libreoffice-writer.desktop LibreOffice-Writer.desktop
link_if_present /usr/share/applications/thonny.desktop             Thonny-Python.desktop
link_if_present /usr/share/applications/qalculate-gtk.desktop      Qalculate.desktop
link_if_present /usr/share/applications/galculator.desktop         Galculator.desktop

# Generate locales, set Plymouth theme, update font cache & create lab accounts inside rootfs
chroot "$ROOTFS" env TRUEOS_TEACHER_PASSWORD="${TRUEOS_TEACHER_PASSWORD:-}" /bin/sh -c '
  set -eu
  locale-gen >/dev/null 2>&1 || true
  update-locale LANG=vi_VN.UTF-8 LANGUAGE="vi_VN:vi:en_US:en" >/dev/null 2>&1 || true
  plymouth-set-default-theme trueos >/dev/null 2>&1 || true
  fc-cache -f || true
  update-desktop-database /usr/share/applications || true

  # Dedicated unprivileged accounts: the service user is never a login user;
  # the live desktop/installer session is a normal, non-admin user used only
  # while the live ISO is running. Do NOT create it with --system: UID_MIN is
  # 1000, and LightDM/deepin-daemon treat lower UIDs as system accounts.
  if ! grep -q '^trueos:' /etc/passwd; then
    useradd --system --no-create-home --home-dir /opt/trueos --shell /usr/sbin/nologin trueos || { echo "ERROR: cannot create trueos service user" >&2; exit 1; }
  fi
  grep -q '^trueos:' /etc/passwd
  if ! grep -q '^trueos-installer:' /etc/group; then
    groupadd --system trueos-installer || { echo "ERROR: cannot create trueos-installer group" >&2; exit 1; }
  fi
  grep -q '^trueos-installer:' /etc/group
  if ! grep -q '^trueos-live:' /etc/passwd; then
    useradd --create-home --home-dir /home/trueos-live --shell /bin/bash --user-group trueos-live || { echo "ERROR: cannot create trueos-live account" >&2; exit 1; }
  fi
  grep -q '^trueos-live:' /etc/passwd
  # Kernel cmdline sets live-config.username=trueos-live + live-config.noroot,
  # so live-config reuses this account and never creates its default passwordless
  # sudo user "user". Fail the build if this account is not a regular login user.
  _live_uid=$(grep "^trueos-live:" /etc/passwd | cut -d: -f3)
  _live_gid=$(grep "^trueos-live:" /etc/passwd | cut -d: -f4)
  [ -n "$_live_uid" ] && [ -n "$_live_gid" ] || { echo "ERROR: live account has no passwd UID/GID" >&2; exit 1; }
  [ "$_live_uid" -ge 1000 ] || { echo "ERROR: trueos-live UID $_live_uid is below UID_MIN 1000" >&2; exit 1; }
  if id -nG trueos-live | grep -qw sudo; then
    echo "ERROR: trueos-live must not be a sudo group member" >&2
    exit 1
  fi
  for _group in audio video trueos-installer; do
    getent group "$_group" >/dev/null 2>&1 || { echo "ERROR: missing live group $_group" >&2; exit 1; }
    usermod -aG "$_group" trueos-live
  done
  # Random, unrecoverable-at-runtime password: autologin needs no password, but
  # there is no known shared credential for the live/installer account.
  _livepw=$(python3 -c "import secrets;print(secrets.token_urlsafe(24))")
  echo "trueos-live:$_livepw" | chpasswd

  # The live session is a locked installer account. Target users and passwords
  # are created by the native installer after the user chooses their identity.
  # Ensure the live account can use the installer socket without sudo.
  _live_uid=$(grep "^trueos-live:" /etc/passwd | cut -d: -f3)
  _live_gid=$(grep "^trueos-live:" /etc/passwd | cut -d: -f4)
  [ -n "$_live_uid" ] && [ -n "$_live_gid" ] || { echo "ERROR: live account has no passwd UID/GID" >&2; exit 1; }

  # The root service must never execute code writable by a normal account.
  chown -R root:root /opt/trueos
  chmod -R a+rX /opt/trueos
  install -d -m 0750 /opt/trueos/edu-store-web/.runtime
  _trueos_uid="$(id -u trueos)"
  _trueos_gid="$(id -g trueos)"
  chown "$_trueos_uid:$_trueos_gid" /opt/trueos/edu-store-web/.runtime
  passwd -l root >/dev/null 2>&1 || true
  root_state="$(passwd -S root 2>/dev/null || true)"
  echo "$root_state" | grep -qE "^root[[:space:]]+L" || {
    echo "ERROR: root account is not locked in the generated rootfs" >&2
    exit 1
  }

  # Synchronize only the live installer desktop. Target users are
  # intentionally absent from the live SquashFS and are created during install.
  mkdir -p /home/trueos-live/Desktop
  for _f in /etc/skel/Desktop/*; do
    [ -e "$_f" ] || continue
    _base="$(basename "$_f")"
    cp -f "$_f" "/home/trueos-live/Desktop/$_base" 2>/dev/null || true
  done
  chmod 0755 "/home/trueos-live/Desktop/"*.desktop 2>/dev/null || true
  _live_uid=$(grep "^trueos-live:" /etc/passwd | cut -d: -f3)
  _installer_gid=$(grep "^trueos-installer:" /etc/group | cut -d: -f3)
  [ -n "$_installer_gid" ] || { echo "ERROR: installer group has no numeric GID" >&2; exit 1; }
  chown -R "$_live_uid:$_installer_gid" /home/trueos-live
  echo "  synced skel icons -> /home/trueos-live/Desktop"

'

# 5.10d Bundle the installer's privileged disk and bootloader toolchain.
# The Deepin 23.1 base ships grub-common only: it has grub-mkconfig/grub-probe
# but no grub-install, no GRUB modules/boot images for either firmware target,
# and no sgdisk. The native installer preflight requires them and cannot pass
# on the base image. apt inside the rootfs is unusable (lastore hook), so fetch
# matching Debian 12 (bookworm) packages on the build host and unpack them with
# dpkg-deb -x, exactly like VS Code and the WebKit typelibs below.
echo "--- [5.10d] Bundling offline installer toolchain (gdisk + GRUB BIOS/UEFI) ---"
INSTALLER_TOOLS_STAGE="$BUILD_DIR/installer-tools"
rm -rf "$INSTALLER_TOOLS_STAGE"
mkdir -p "$INSTALLER_TOOLS_STAGE/debs" "$INSTALLER_TOOLS_STAGE/rootfs"
if (cd "$INSTALLER_TOOLS_STAGE/debs" && apt-get download gdisk grub2-common grub-common grub-efi-amd64-bin grub-pc-bin); then
    for _deb in "$INSTALLER_TOOLS_STAGE/debs/"*.deb; do
        echo "  extracting $(basename "$_deb")"
        dpkg-deb -x "$_deb" "$INSTALLER_TOOLS_STAGE/rootfs"
    done
    # Overlay the complete toolchain so grub-install, grub-mkimage, modules and
    # grub-mkconfig all come from the same package version. The rootfs is
    # usr-merged (/sbin -> usr/sbin), while gdisk's .deb ships files under
    # /sbin, so merge usr/ and etc/ explicitly and install its binaries into
    # usr/sbin instead of letting a raw copy replace the /sbin symlink.
    cp -a "$INSTALLER_TOOLS_STAGE/rootfs/usr/." "$ROOTFS/usr/"
    if [ -d "$INSTALLER_TOOLS_STAGE/rootfs/etc" ]; then
        cp -a "$INSTALLER_TOOLS_STAGE/rootfs/etc/." "$ROOTFS/etc/"
    fi
    if [ -d "$INSTALLER_TOOLS_STAGE/rootfs/sbin" ]; then
        for _gbin in sgdisk gdisk cgdisk fixparts; do
            if [ -f "$INSTALLER_TOOLS_STAGE/rootfs/sbin/$_gbin" ]; then
                install -m 0755 "$INSTALLER_TOOLS_STAGE/rootfs/sbin/$_gbin" "$ROOTFS/usr/sbin/$_gbin"
            fi
        done
    fi
    for _tool in usr/sbin/grub-install usr/lib/grub/i386-pc/grub-bios-setup usr/sbin/grub-mkconfig usr/sbin/grub-probe usr/bin/grub-mkimage usr/sbin/sgdisk; do
        [ -x "$ROOTFS/$_tool" ] || { echo "ERROR: installer tool missing after offline bundle: $_tool" >&2; exit 1; }
    done
    [ -L "$ROOTFS/sbin" ] || { echo "ERROR: rootfs /sbin is no longer the expected usr-merge symlink" >&2; exit 1; }
    for _moddir in usr/lib/grub/i386-pc usr/lib/grub/x86_64-efi; do
        [ -f "$ROOTFS/$_moddir/normal.mod" ] || { echo "ERROR: GRUB module directory incomplete: $_moddir" >&2; exit 1; }
    done
    [ -f "$ROOTFS/usr/lib/grub/i386-pc/boot.img" ] || { echo "ERROR: GRUB BIOS boot.img missing" >&2; exit 1; }
    echo "  installer toolchain bundled: sgdisk + GRUB BIOS (i386-pc) + UEFI (x86_64-efi)"
else
    echo "ERROR: cannot download Debian packages for the offline installer toolchain" >&2
    exit 1
fi
rm -rf "$INSTALLER_TOOLS_STAGE"

# 5.10e Bundle Visual Studio Code without apt.
# VS Code is an Electron app: the .deb is self-contained apart from system GTK/NSS
# libraries the Deepin image already ships. `dpkg-deb -x` sidesteps the broken
# lastore apt hook entirely, exactly like the WebKit typelib step above.
echo "--- [5.10e] Bundling Visual Studio Code (offline) ---"
VSCODE_DEB_URL="https://update.code.visualstudio.com/latest/linux-deb-x64/stable"
VSCODE_DEB="$BUILD_DIR/vscode-amd64.deb"
VSCODE_STAGE="$BUILD_DIR/vscode-stage"

extract_deb() {
    _deb="$1"; _dst="$2"
    if command -v dpkg-deb >/dev/null 2>&1; then
        dpkg-deb -x "$_deb" "$_dst"
        return $?
    fi
    command -v ar >/dev/null 2>&1 || return 1
    _data="$(ar t "$_deb" 2>/dev/null | grep '^data\.tar' | head -n 1)"
    [ -n "$_data" ] || return 1
    mkdir -p "$_dst"
    ar p "$_deb" "$_data" | tar -xJ -C "$_dst" 2>/dev/null && return 0
    ar p "$_deb" "$_data" | tar -xz -C "$_dst" 2>/dev/null && return 0
    return 1
}

if [ ! -s "$VSCODE_DEB" ]; then
    curl -fL --retry 3 --retry-all-errors --http1.1 --continue-at - \
        -o "$VSCODE_DEB" "$VSCODE_DEB_URL" 2>/dev/null || true
fi
if [ -s "$VSCODE_DEB" ]; then
    rm -rf "$VSCODE_STAGE"; mkdir -p "$VSCODE_STAGE"
    if extract_deb "$VSCODE_DEB" "$VSCODE_STAGE" && [ -x "$VSCODE_STAGE/usr/share/code/code" ]; then
        mkdir -p "$ROOTFS/usr/share/code"
        rsync -a "$VSCODE_STAGE/usr/share/code/" "$ROOTFS/usr/share/code/"
        [ -f "$VSCODE_STAGE/usr/share/pixmaps/vscode.png" ] && \
            cp -f "$VSCODE_STAGE/usr/share/pixmaps/vscode.png" "$ROOTFS/usr/share/pixmaps/vscode.png"
        echo "  VS Code bundled: $(du -sh "$ROOTFS/usr/share/code" | cut -f1) at /usr/share/code"
    else
        echo "  WARNING: could not extract the VS Code .deb"
    fi
    rm -rf "$VSCODE_STAGE"
else
    echo "  WARNING: could not download VS Code; the launcher will report it is missing"
fi

cat > "$ROOTFS/usr/local/bin/trueos-code" <<'EOF'
#!/bin/sh
# TrueOS VS Code launcher.
#  - --no-sandbox: the live ISO runs from a read-only squashfs without the Chrome
#    setuid helper, so the sandbox cannot start; VS Code otherwise refuses to run.
#  - --max-memory caps the renderer for 4GB school machines with zram.
#  - --disable-gpu only inside VMs, where llvmpipe makes Electron crawl.
CODE_BIN=/usr/share/code/code
if [ ! -x "$CODE_BIN" ]; then
    echo "TrueOS: Visual Studio Code chưa có trong ảnh này (bản build thiếu .deb)." >&2
    exit 127
fi
FLAGS="--no-sandbox --disable-dev-shm-usage --max-memory=1024"
FLAGS="$FLAGS --user-data-dir=${HOME}/.config/TrueOS/Code --extensions-dir=${HOME}/.vscode/extensions"
if grep -qiE 'QEMU|Bochs|VirtualBox|VMware|KVM' /sys/class/dmi/id/sys_vendor /sys/class/dmi/id/product_name 2>/dev/null; then
    FLAGS="$FLAGS --disable-gpu"
fi
exec "$CODE_BIN" $FLAGS "$@"
EOF
chmod 0755 "$ROOTFS/usr/local/bin/trueos-code"

# `code` on PATH for people who type it in a terminal.
if [ ! -e "$ROOTFS/usr/bin/code" ]; then
    ln -s /usr/local/bin/trueos-code "$ROOTFS/usr/bin/code"
fi

# Vietnamese language pack for VS Code, installed at build time into a template so
# every account gets it without network access. Best-effort: the Marketplace may
# reject automated downloads; the English UI is still fully usable.
VSCODE_EXT_TPL="$ROOTFS/opt/trueos/vscode-extensions"
mkdir -p "$VSCODE_EXT_TPL"
if [ -x "$ROOTFS/usr/share/code/code" ]; then
    # The apt block unmounted /proc earlier; Electron's CLI needs it.
    mkdir -p "$ROOTFS/proc"
    mount -t proc proc "$ROOTFS/proc" 2>/dev/null || true
    timeout 180 chroot "$ROOTFS" /usr/share/code/code \
        --no-sandbox --disable-gpu --user-data-dir=/tmp/vscode-cli \
        --extensions-dir=/opt/trueos/vscode-extensions \
        --install-extension MS-CEINTL.vscode-language-pack-vi \
        >/dev/null 2>&1 || true
    umount -lf "$ROOTFS/proc" 2>/dev/null || true
    rm -rf "$ROOTFS/tmp/vscode-cli"
    if ls -d "$VSCODE_EXT_TPL"/ms-ceintl.vscode-language-pack-vi* >/dev/null 2>&1; then
        echo "  + VS Code Vietnamese language pack installed"
    else
        echo "  - VS Code language pack unavailable (English UI fallback)"
    fi
fi

# Dark, branded VS Code defaults (Google Sans Code + Default Dark Modern).
VSCODE_USER_DIR="$ROOTFS/etc/skel/.config/Code/User"
mkdir -p "$VSCODE_USER_DIR" "$ROOTFS/etc/skel/.vscode"
cat > "$VSCODE_USER_DIR/settings.json" <<'EOF'
{
  "workbench.colorTheme": "Default Dark Modern",
  "workbench.preferredDarkColorTheme": "Default Dark Modern",
  "window.autoDetectColorScheme": false,
  "editor.fontFamily": "'Google Sans Code', 'Noto Mono', monospace",
  "editor.fontSize": 14,
  "editor.lineHeight": 1.6,
  "editor.fontLigatures": true,
  "terminal.integrated.fontFamily": "'Google Sans Code', 'Noto Mono', monospace",
  "terminal.integrated.fontSize": 13,
  "workbench.startupEditor": "none",
  "workbench.iconTheme": "vs-seti",
  "telemetry.telemetryLevel": "off",
  "update.mode": "none",
  "extensions.autoCheckUpdates": false,
  "extensions.autoUpdate": false,
  "git.autofetch": false,
  "explorer.confirmDelete": false
}
EOF
cat > "$ROOTFS/etc/skel/.vscode/argv.json" <<'EOF'
{
  "locale": "vi"
}
EOF

# Seed the VS Code profile (and language pack when present) into every real home.
for _home in "$ROOTFS/home/trueos-live" "$ROOTFS/root"; do
    [ -d "$_home" ] || continue
    _own="$(stat -c '%u:%g' "$_home")"
    mkdir -p "$_home/.config/Code/User" "$_home/.vscode" "$_home/.config/TrueOS"
    cp -f "$VSCODE_USER_DIR/settings.json" "$_home/.config/Code/User/settings.json"
    cp -f "$ROOTFS/etc/skel/.vscode/argv.json" "$_home/.vscode/argv.json"
    if [ -d "$VSCODE_EXT_TPL" ]; then
        mkdir -p "$_home/.vscode/extensions"
        for _ext in "$VSCODE_EXT_TPL"/*/; do
            [ -d "$_ext" ] || continue
            cp -a "$_ext" "$_home/.vscode/extensions/" 2>/dev/null || true
        done
    fi
    # The whole config tree must belong to the user: root-owned ~/.config makes
    # VS Code fail with EACCES when it creates its user-data directory.
    chown -R "$_own" "$_home/.config" "$_home/.vscode" 2>/dev/null || true
done

# 5.10d Seed DDE 23 wallpaper state outside chroot. The Python JSON block must not
# live inside `chroot /bin/sh -c '...'`: its quoted strings would terminate the outer
# shell argument and corrupt the build even if a superficial bash -n passes.
TRUEOS_WP_URI="file:///usr/share/backgrounds/deepin/desktop.jpg"
DCFG="$ROOTFS/usr/share/dsg/configs/org.deepin.dde.appearance/org.deepin.dde.appearance.json"
if [ -f "$DCFG" ]; then
    python3 - "$DCFG" "$TRUEOS_WP_URI" <<'PYEOF'
import json
import sys

path, wallpaper = sys.argv[1], sys.argv[2]
with open(path, encoding="utf-8") as handle:
    data = json.load(handle)
contents = data.setdefault("contents", {})
if "Background_Uris" in contents:
    contents["Background_Uris"]["value"] = [wallpaper]
if "Wallpaper_Uris" in contents:
    # DDE 23 keeps this key as a JSON *string* mapping every workspace (for
    # example "Primary&&1") to a URI. Writing a bare URI here makes
    # dde-appearance reject the value at first login and rewrite its own
    # compiled-in default list, which is how the Deepin brand wallpaper kept
    # coming back on the live session.
    contents["Wallpaper_Uris"]["value"] = json.dumps({"Primary&&1": wallpaper})
if "All_Wallpaper_Uris" in contents:
    contents["All_Wallpaper_Uris"]["value"] = [wallpaper]
# TrueOS defaults: dark theme + Google Sans family. Theme_Auto stays off so a
# light desktop never comes back after a reboot.
if "Theme_Auto" in contents:
    contents["Theme_Auto"]["value"] = False
if "Gtk_Theme" in contents:
    contents["Gtk_Theme"]["value"] = "deepin-dark"
if "Font_Standard" in contents:
    contents["Font_Standard"]["value"] = "Google Sans"
if "Font_Monospace" in contents:
    contents["Font_Monospace"]["value"] = "Google Sans Code"
with open(path, "w", encoding="utf-8") as handle:
    json.dump(data, handle, ensure_ascii=False, indent=2)
print("dconfig wallpaper keys updated")
PYEOF
else
    echo "WARNING: missing DDE dconfig JSON: $DCFG"
fi

# DTK is the toolkit behind dde-shell, dde-launcher and most Deepin apps. Its
# dark mode is a separate dconfig file. The value is DTK's ThemeType enum:
# 1 = Light, 2 = Dark (0 is unset), so dark must be written as 2.
DTK_CFG="$ROOTFS/usr/share/dsg/configs/org.deepin.dtk.preference.json"
if [ -f "$DTK_CFG" ]; then
    python3 - "$DTK_CFG" <<'PYEOF'
import json
import sys

path = sys.argv[1]
with open(path, encoding="utf-8") as handle:
    data = json.load(handle)
contents = data.setdefault("contents", {})
if "themeType" in contents:
    contents["themeType"]["value"] = 2
if "sizeMode" in contents:
    contents["sizeMode"]["value"] = 0
if "enableDtkAnimations" in contents:
    contents["enableDtkAnimations"]["value"] = True
with open(path, "w", encoding="utf-8") as handle:
    json.dump(data, handle, ensure_ascii=False, indent=2)
print("DTK preference: dark theme + animations seeded")
PYEOF
else
    echo "WARNING: missing DTK preference config: $DTK_CFG"
fi
rm -rf "$ROOTFS/var/lib/dde-dconfig-daemon" 2>/dev/null || true

# Belt and braces: when Appearance1 cannot be reached over D-Bus, dde-shell falls
# back to the wallpaper list compiled into dde-appearance. Those built-in entries
# are these five files, so paint the TrueOS artwork over every one of them and no
# fallback path can bring the Deepin brand wallpaper back.
for _wp_default in \
    "$ROOTFS/usr/share/wallpapers/deepin/deepin-default.jpg" \
    "$ROOTFS/usr/share/wallpapers/deepin/deepin-theme-1.jpg" \
    "$ROOTFS/usr/share/wallpapers/deepin/deepin-theme-3.jpg" \
    "$ROOTFS/usr/share/wallpapers/deepin/sourav-ghosh-gTvhFsQMqnA-unsplash.jpg" \
    "$ROOTFS/usr/share/wallpapers/deepin/Colorful-Abstraction03.jpg"; do
    install_wallpaper "$TRUEOS_WP_JPG" "$_wp_default"
done

# Deepin 23 ships 90_/91_ schema overrides, so use a 99_ filename and the schema ID.
SCHEMA_DIR="$ROOTFS/usr/share/glib-2.0/schemas"
if [ -d "$SCHEMA_DIR" ]; then
    rm -f "$SCHEMA_DIR/50_trueos-wallpaper.gschema.override" \
          "$SCHEMA_DIR/9?_trueos-wallpaper.gschema.override"
    cat > "$SCHEMA_DIR/99_trueos-wallpaper.gschema.override" <<EOF
[com.deepin.dde.appearance]
wallpaper-uris='{"Primary&&1":"$TRUEOS_WP_URI"}'
background-uris=['$TRUEOS_WP_URI']

[com.deepin.wrap.gnome.desktop.background]
picture-uri='$TRUEOS_WP_URI'
picture-options='zoom'
EOF
    cat > "$SCHEMA_DIR/98_trueos-theme.gschema.override" <<EOF
[org.gnome.desktop.interface]
gtk-theme='deepin-dark'
color-scheme='prefer-dark'
font-name='Google Sans 10.5'
monospace-font-name='Google Sans Code 10.5'

[org.gnome.desktop.background]
picture-uri='$TRUEOS_WP_URI'
picture-uri-dark='$TRUEOS_WP_URI'
picture-options='zoom'
EOF
    # The build container does not ship glib-compile-schemas (libglib2.0-bin is
    # missing there), which silently left gtk-theme at its Adwaita default. The
    # Deepin rootfs does have it, so compile inside the chroot as a fallback.
    if command -v glib-compile-schemas >/dev/null 2>&1; then
        glib-compile-schemas "$SCHEMA_DIR" || echo "WARNING: schema compile failed"
    elif [ -x "$ROOTFS/usr/bin/glib-compile-schemas" ]; then
        chroot "$ROOTFS" glib-compile-schemas /usr/share/glib-2.0/schemas \
            || echo "WARNING: schema compile failed inside chroot"
    else
        echo "WARNING: glib-compile-schemas unavailable; theme defaults not compiled"
    fi
fi

# Re-assert dark theme + brand fonts at every login (dconf needs a live session).
cat > "$ROOTFS/usr/local/bin/trueos-apply-theme.sh" <<'EOF'
#!/bin/sh
# TrueOS dark theme guard: runs from XDG autostart once the session bus is up.
if grep -qw 'trueos.installer=1' /proc/cmdline 2>/dev/null; then exit 0; fi
gsettings set org.gnome.desktop.interface gtk-theme 'deepin-dark' 2>/dev/null || true
gsettings set org.gnome.desktop.interface color-scheme 'prefer-dark' 2>/dev/null || true
gsettings set org.gnome.desktop.interface font-name 'Google Sans 10.5' 2>/dev/null || true
gsettings set org.gnome.desktop.interface monospace-font-name 'Google Sans Code 10.5' 2>/dev/null || true
# Keep the lock screen on the TrueOS artwork instead of a blank/dark default.
gsettings set org.gnome.desktop.background picture-uri 'file:///usr/share/backgrounds/deepin/desktop.jpg' 2>/dev/null || true
gsettings set org.gnome.desktop.background picture-uri-dark 'file:///usr/share/backgrounds/deepin/desktop.jpg' 2>/dev/null || true
EOF
chmod 0755 "$ROOTFS/usr/local/bin/trueos-apply-theme.sh"
cat > "$ROOTFS/etc/xdg/autostart/trueos-theme.desktop" <<'EOF'
[Desktop Entry]
Version=1.0
Type=Application
Name=TrueOS Dark Theme
Name[vi]=Giao diện tối TrueOS
Comment=Áp giao diện tối và font Google Sans cho phiên đăng nhập
Exec=/usr/local/bin/trueos-apply-theme.sh
Terminal=false
NoDisplay=true
X-GNOME-Autostart-enabled=true
EOF

# The live session user is already present in the image; remove stale per-user state
# so DDE cannot keep the old Deepin wallpaper over the new defaults.
for _home in "$ROOTFS/home/trueos-installer" "$ROOTFS/root"; do
    [ -d "$_home" ] || continue
    rm -f "$_home/.config/dconf/user" 2>/dev/null || true
    rm -rf "$_home/.cache/deepin/dde-daemon" "$_home/.cache/dde-daemon" 2>/dev/null || true
    rm -f "$_home/.config/deepin/dde-daemon.conf" 2>/dev/null || true
done
# Remove target-account remnants inherited from the base image; the native
# installer will create the requested account on the target filesystem.
rm -rf "$ROOTFS/home/hocsinh" "$ROOTFS/home/giaovien"
find "$ROOTFS/etc/skel" "$ROOTFS/home" \
    -iname '*deepin-installer*' -prune -exec rm -rf {} + 2>/dev/null || true

# Fail closed if inherited Deepin installer artifacts survived the replacement.
for _artifact in "$ROOTFS/etc/deepin-installer" "$ROOTFS/etc/deepin-installer.conf" "$ROOTFS/usr/share/deepin-installer"; do
    [ ! -e "$_artifact" ] || { echo "ERROR: inherited Deepin installer artifact remains: $_artifact" >&2; exit 1; }
done
_leftover="$(find "$ROOTFS/etc" "$ROOTFS/usr/share" "$ROOTFS/home" -iname '*deepin-installer*' -print -quit 2>/dev/null || true)"
if [ -n "$_leftover" ]; then
    echo "ERROR: inherited Deepin installer desktop/autostart artifact remains: $_leftover" >&2
    exit 1
fi

# Fail if the native installer payload itself is incomplete.
test -x "$ROOTFS/usr/local/sbin/trueos-installer"
test -x "$ROOTFS/usr/lib/trueos-installer/trueos_installer.py"
test -S "$ROOTFS/run/trueos-installer.sock" 2>/dev/null || true

echo "=== [6/8] Preparing early-boot initramfs Plymouth cpio overlay (before deleting ROOTFS) ==="
INITRD_OVL="$BUILD_DIR/initrd-plymouth-ovl"
mkdir -p \
    "$INITRD_OVL/usr/share/plymouth/themes/trueos" \
    "$INITRD_OVL/etc/plymouth" \
    "$INITRD_OVL/etc/alternatives"
cp -a "$ROOTFS/usr/share/plymouth/themes/trueos/"* "$INITRD_OVL/usr/share/plymouth/themes/trueos/"
cp "$ROOTFS/etc/plymouth/plymouthd.conf" "$INITRD_OVL/etc/plymouth/plymouthd.conf"
ln -sfn /usr/share/plymouth/themes/trueos/trueos.plymouth "$INITRD_OVL/etc/alternatives/default.plymouth"
if [ -d "$ROOTFS/usr/share/plymouth/themes/deepin-logo" ]; then
    mkdir -p "$INITRD_OVL/usr/share/plymouth/themes/deepin-logo"
    cp -a "$ROOTFS/usr/share/plymouth/themes/deepin-logo/"* "$INITRD_OVL/usr/share/plymouth/themes/deepin-logo/" || true
fi
# Bundle Plymouth script.so plugin & label.so into initramfs overlay so animated script theme always loads
for ply_mod in script.so two-step.so label.so label-pango.so label-freetype.so; do
    if [ -f "$ROOTFS/usr/lib/x86_64-linux-gnu/plymouth/$ply_mod" ]; then
        mkdir -p "$INITRD_OVL/usr/lib/x86_64-linux-gnu/plymouth"
        cp "$ROOTFS/usr/lib/x86_64-linux-gnu/plymouth/$ply_mod" "$INITRD_OVL/usr/lib/x86_64-linux-gnu/plymouth/$ply_mod"
    fi
done
PLY_CPIO_GZ="$BUILD_DIR/trueos-plymouth-overlay.cpio.gz"
(cd "$INITRD_OVL" && find . | LC_ALL=C sort | cpio -o -H newc --quiet | gzip -9 > "$PLY_CPIO_GZ")
ls -lh "$PLY_CPIO_GZ"

echo "=== [7/8] Repacking SquashFS with zstd ==="
# Belt-and-braces: never capture live /proc, /sys or /dev/pts contents even if a
# stray mount survived the 5.10 cleanup.
mksquashfs "$ROOTFS" "$SQUASH_OUT" \
    -comp zstd -Xcompression-level 3 -b 1M -noappend \
    -e proc sys dev/pts
rm -rf "$ROOTFS"
ls -lh "$SQUASH_OUT"

echo "=== [8/8] Patching GRUB/ISOLINUX (vi_VN, auto-boot, TrueOS splash, initrd overlay) & building $ISO_NAME ==="
ISO_MNT="$BUILD_DIR/iso-mnt"
ISO_TREE="$BUILD_DIR/iso-tree"
mkdir -p "$ISO_MNT" "$ISO_TREE"
mount -o loop,ro "$BASE_ISO" "$ISO_MNT"
rsync -a --exclude='filesystem.squashfs' "$ISO_MNT/" "$ISO_TREE/"
umount "$ISO_MNT"
chmod -R u+w "$ISO_TREE"
mkdir -p "$(dirname "$ISO_TREE$ISO_SQUASH_PATH")"
mv "$SQUASH_OUT" "$ISO_TREE$ISO_SQUASH_PATH"

# Append animated TrueOS Plymouth overlay onto live initramfs images
for initrd_file in "$ISO_TREE/live/initrd-6.6" "$ISO_TREE/live/initrd"; do
    if [ -f "$initrd_file" ]; then
        cat "$PLY_CPIO_GZ" >> "$initrd_file"
        echo "Appended TrueOS animated Plymouth overlay to $initrd_file"
    fi
done

# Replace GRUB & ISOLINUX boot splash images with TrueOS Logo + "TrueOS Powered by Deepin"
[ -d "$ISO_TREE/boot/grub" ] && cp "$BRAND_OUT/grub-background.png" "$ISO_TREE/boot/grub/background.png"
if [ -d "$ISO_TREE/isolinux" ]; then
    cp "$BRAND_OUT/isolinux-background.png" "$ISO_TREE/isolinux/background.png"
    cp "$BRAND_OUT/isolinux-background1.png" "$ISO_TREE/isolinux/background1.png"
    cp "$BRAND_OUT/isolinux-splash.png" "$ISO_TREE/isolinux/splash.png"
fi

# TrueOS live account policy lives on the kernel command line, not only in
# lightdm.conf.d: live-config's 0030-user-setup/0040-sudo/0100-lightdm components
# otherwise create a separate passwordless-sudo "user" (UID 1000) and rewrite
# autologin to it. Every entry carries live-config.username=trueos-live and
# live-config.noroot so the prepared non-admin trueos-live account is reused,
# no NOPASSWD sudo rule is generated, and installer mode connects to its socket.
# Rewrite UEFI GRUB menu: auto-boot in 4s, Vietnamese locale, Zero Chinese, TrueOS branding + Safe Graphics
if [ -f "$ISO_TREE/boot/grub/grub.cfg" ]; then
    cat > "$ISO_TREE/boot/grub/grub.cfg" <<'EOF'
if loadfont /boot/grub/unicode.pf2 ; then
	set gfxmode=1280x800,1024x768,auto
	insmod efi_gop
	insmod efi_uga
	insmod gfxterm
	insmod png
	terminal_output gfxterm
fi

set default=0
set timeout=4
set menu_color_normal=white/black
set menu_color_highlight=black/light-cyan
background_image /boot/grub/background.png

menuentry "Try TrueOS v1.0 Live Desktop (Powered by Deepin)" {
	set gfxpayload=keep
	linux	/live/vmlinuz-6.6 boot=live components quiet splash union=overlay live-config.username=trueos-live live-config.noroot locales=vi_VN.UTF-8 keyboard-layouts=us timezone=Asia/Ho_Chi_Minh console=tty --
	initrd	/live/initrd-6.6
}
menuentry "Try TrueOS v1.0 Live Desktop (Safe Graphics / nomodeset)" {
	set gfxpayload=1024x768x32,keep
	linux	/live/vmlinuz-6.6 boot=live components quiet splash nomodeset union=overlay live-config.username=trueos-live live-config.noroot locales=vi_VN.UTF-8 keyboard-layouts=us timezone=Asia/Ho_Chi_Minh console=tty --
	initrd	/live/initrd-6.6
}
menuentry "Install TrueOS v1.0 to Disk (Kernel 6.6 LTS)" {
	set gfxpayload=keep
	linux	/live/vmlinuz-6.6 boot=live components quiet splash union=overlay trueos.installer=1 live-config.username=trueos-live live-config.noroot locales=vi_VN.UTF-8 keyboard-layouts=us timezone=Asia/Ho_Chi_Minh console=tty --
	initrd	/live/initrd-6.6
}
menuentry "Install TrueOS v1.0 to Disk (Safe Graphics / nomodeset)" {
	set gfxpayload=1024x768x32,keep
	linux	/live/vmlinuz-6.6 boot=live components quiet splash nomodeset union=overlay trueos.installer=1 live-config.username=trueos-live live-config.noroot locales=vi_VN.UTF-8 keyboard-layouts=us timezone=Asia/Ho_Chi_Minh console=tty --
	initrd	/live/initrd-6.6
}
menuentry "Check TrueOS ISO SHA256 Integrity" {
	set gfxpayload=keep
	linux	/live/vmlinuz-6.6 boot=live components quiet splash union=overlay locales=vi_VN.UTF-8 init=/usr/bin/deepinisocheck.sh --
	initrd	/live/initrd-6.6
}
EOF
fi

# Rewrite BIOS ISOLINUX menu: 4s auto-boot timeout, Vietnamese locale, Zero Chinese, TrueOS branding
if [ -d "$ISO_TREE/isolinux" ]; then
    cat > "$ISO_TREE/isolinux/isolinux.cfg" <<'EOF'
include menu.cfg
default vesamenu.c32
prompt 0
timeout 40
EOF
    cp "$ISO_TREE/isolinux/isolinux.cfg" "$ISO_TREE/isolinux/syslinux.cfg"

    cat > "$ISO_TREE/isolinux/menu.cfg" <<'EOF'
menu hshift 0
menu width 82

menu title TrueOS v1.0 Boot Menu (Powered by Deepin)
include stdmenu.cfg
include live.cfg
menu clear
EOF

    cat > "$ISO_TREE/isolinux/live.cfg" <<'EOF'
label live
	menu label ^Try TrueOS v1.0 Live Desktop (Powered by Deepin)
	menu default
	linux /live/vmlinuz-6.6
	initrd /live/initrd-6.6
	append boot=live components quiet splash vga=791 union=overlay live-config.username=trueos-live live-config.noroot locales=vi_VN.UTF-8 keyboard-layouts=us timezone=Asia/Ho_Chi_Minh

label live-safe
	menu label Try TrueOS v1.0 Live (^Safe Graphics / nomodeset)
	linux /live/vmlinuz-6.6
	initrd /live/initrd-6.6
	append boot=live components quiet splash nomodeset vga=791 union=overlay live-config.username=trueos-live live-config.noroot locales=vi_VN.UTF-8 keyboard-layouts=us timezone=Asia/Ho_Chi_Minh

label install
	menu label ^Install TrueOS v1.0 to Disk (Kernel 6.6 LTS)
	linux /live/vmlinuz-6.6
	initrd /live/initrd-6.6
	append boot=live components quiet splash vga=791 union=overlay trueos.installer=1 live-config.username=trueos-live live-config.noroot locales=vi_VN.UTF-8 keyboard-layouts=us timezone=Asia/Ho_Chi_Minh

label install-safe
	menu label Install TrueOS v1.0 (Safe Graphics / nomodeset)
	linux /live/vmlinuz-6.6
	initrd /live/initrd-6.6
	append boot=live components quiet splash nomodeset vga=791 union=overlay trueos.installer=1 live-config.username=trueos-live live-config.noroot locales=vi_VN.UTF-8 keyboard-layouts=us timezone=Asia/Ho_Chi_Minh

label live-sha256check
	menu label ^Check TrueOS ISO SHA256
	linux /live/vmlinuz-6.6
	initrd /live/initrd-6.6
	append boot=live components quiet splash union=overlay locales=vi_VN.UTF-8 init=/usr/bin/deepinisocheck.sh
EOF
fi

dd if="$BASE_ISO" bs=1 count=432 of="$BUILD_DIR/mbr.bin" status=none
rm -f "$BASE_ISO"

set -- -iso-level 3 -r -J -joliet-long -V "TRUEOS_V1"
if [ -f "$ISO_TREE/isolinux/isolinux.bin" ]; then
    set -- "$@" -isohybrid-mbr "$BUILD_DIR/mbr.bin" -c isolinux/boot.cat -b isolinux/isolinux.bin -no-emul-boot -boot-load-size 4 -boot-info-table
else
    BIOS_FOUND="$(find "$ISO_TREE" -maxdepth 4 \( -name 'eltorito.img' -o -name 'bios.img' \) | head -n 1 || true)"
    if [ -n "$BIOS_FOUND" ]; then
        BIOS_REL="${BIOS_FOUND#"$ISO_TREE/"}"
        mkdir -p "$ISO_TREE/boot"
        set -- "$@" --grub2-mbr "$BUILD_DIR/mbr.bin" -c boot/boot.cat -b "$BIOS_REL" -no-emul-boot -boot-load-size 4 -boot-info-table --grub2-boot-info
    fi
fi

EFI_FOUND="$(find "$ISO_TREE" -maxdepth 4 \( -name 'efi.img' -o -name 'efiboot.img' \) | head -n 1 || true)"
EFI_REL=""
if [ -n "$EFI_FOUND" ]; then
    EFI_REL="${EFI_FOUND#"$ISO_TREE/"}"
elif [ -d "$ISO_TREE/EFI" ]; then
    mkdir -p "$ISO_TREE/boot/grub"
    dd if=/dev/zero of="$ISO_TREE/boot/grub/efi.img" bs=1M count=24 status=none
    mkfs.vfat -n TRUEOS_EFI "$ISO_TREE/boot/grub/efi.img" >/dev/null
    mcopy -s -i "$ISO_TREE/boot/grub/efi.img" "$ISO_TREE/EFI" ::/
    EFI_REL="boot/grub/efi.img"
fi
if [ -n "$EFI_REL" ]; then
    set -- "$@" -eltorito-alt-boot -e "$EFI_REL" -no-emul-boot -isohybrid-gpt-basdat
fi

xorriso -as mkisofs "$@" -o "$OUT_ISO" "$ISO_TREE"

rm -rf "$BUILD_DIR"
test -s "$OUT_ISO" || { echo "Expected ISO not found: $OUT_ISO" >&2; exit 1; }
(cd "$OUT_DIR" && sha256sum "$ISO_NAME" > "$ISO_NAME.sha256")
# Split into 1800M parts for GitHub Release (2GB per-asset cap)
(cd "$OUT_DIR" && rm -f "$ISO_NAME.part."* && split -b 1800M -d "$ISO_NAME" "$ISO_NAME.part.")
ls -lh "$OUT_DIR"
cat "$OUT_DIR/$ISO_NAME.sha256"
