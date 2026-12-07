#!/usr/bin/env bash
set -euo pipefail

# EduOS — Install Fluent Solid Theme, Papirus Icons & Windows-style XFCE layout
# Optimized for Intel i3-7100 + 4GB RAM + 1TB HDD (solid theme, zero blur, compact spacing).

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
CONFIG_DIR="${REPO_ROOT}/desktop-winlike/configs"

MODE="dry-run"
THEME_DEST="/usr/share/themes"
USER_XFCE_DIR="${HOME}/.config/xfce4/xfconf/xfce-perchannel-xml"
USER_PANEL_DIR="${HOME}/.config/xfce4/panel"

usage() {
  cat <<'EOF'
Usage: install_fluent_theme_linux.sh [--dry-run | --apply]

Options:
  --dry-run   Print planned installation & XFCE configuration steps without modifying the system (default).
  --apply     Install packages, clone/install Fluent-gtk-theme (--tweaks solid round), and copy XFCE configs.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) MODE="dry-run"; shift ;;
    --apply) MODE="apply"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage; exit 2 ;;
  esac
done

run_cmd() {
  if [[ "$MODE" == "dry-run" ]]; then
    printf '[dry-run] %s\n' "$*"
  else
    printf '[apply]   %s\n' "$*"
    eval "$@"
  fi
}

echo "=== EduOS Fluent Theme & Windows Layout Installer (mode=${MODE}) ==="
echo "Config source: ${CONFIG_DIR}"

echo "[1/4] Packages for Debian/Ubuntu XFCE (Papirus + Bibata + Roboto + Whisker Menu):"
run_cmd "sudo apt-get update"
run_cmd "sudo apt-get install -y papirus-icon-theme bibata-cursor-theme fonts-roboto xfce4-whiskermenu-plugin xfce4-pulseaudio-plugin gtk2-engines-murrine sassc git"

echo "[2/4] Fluent-gtk-theme (SOLID variant, no backdrop blur):"
TMP_THEME_DIR="/tmp/eduos-fluent-gtk-theme"
if [[ "$MODE" == "dry-run" ]]; then
  echo "[dry-run] git clone --depth=1 https://github.com/vinceliuice/Fluent-gtk-theme.git ${TMP_THEME_DIR}"
  echo "[dry-run] sudo ${TMP_THEME_DIR}/install.sh -d ${THEME_DEST} -c light dark -s compact --tweaks solid round"
else
  rm -rf "${TMP_THEME_DIR}"
  git clone --depth=1 https://github.com/vinceliuice/Fluent-gtk-theme.git "${TMP_THEME_DIR}"
  sudo "${TMP_THEME_DIR}/install.sh" -d "${THEME_DEST}" -c light dark -s compact --tweaks solid round
  rm -rf "${TMP_THEME_DIR}"
fi

echo "[3/4] Applying Windows-style XFCE configs (Taskbar bottom, O|HMC buttons, compositor OFF):"
run_cmd "mkdir -p '${USER_XFCE_DIR}' '${USER_PANEL_DIR}/launcher-2' '${USER_PANEL_DIR}/launcher-3' '${USER_PANEL_DIR}/launcher-4' '${USER_PANEL_DIR}/launcher-5' '${HOME}/.config/gtk-3.0'"
run_cmd "cp '${CONFIG_DIR}/xfce4-panel.xml' '${USER_XFCE_DIR}/xfce4-panel.xml'"
run_cmd "cp '${CONFIG_DIR}/xfwm4.xml' '${USER_XFCE_DIR}/xfwm4.xml'"
run_cmd "cp '${CONFIG_DIR}/xsettings.xml' '${USER_XFCE_DIR}/xsettings.xml'"
run_cmd "cp '${CONFIG_DIR}/whiskermenu-1.rc' '${USER_PANEL_DIR}/whiskermenu-1.rc'"
run_cmd "cp '${CONFIG_DIR}/gtk.css' '${HOME}/.config/gtk-3.0/gtk.css'"
run_cmd "cp '${REPO_ROOT}/demo-kit/desktop/edu-store.desktop' '${USER_PANEL_DIR}/launcher-2/edu-store.desktop'"
run_cmd "cp '${REPO_ROOT}/demo-kit/desktop/eduos-focus-guard.desktop' '${USER_PANEL_DIR}/launcher-5/eduos-focus-guard.desktop'"
if [[ -f /usr/share/applications/thunar.desktop ]] || [[ "$MODE" == "dry-run" ]]; then
  run_cmd "cp /usr/share/applications/thunar.desktop '${USER_PANEL_DIR}/launcher-3/thunar.desktop'"
fi
if [[ -f /usr/share/applications/firefox-esr.desktop ]] || [[ "$MODE" == "dry-run" ]]; then
  run_cmd "cp /usr/share/applications/firefox-esr.desktop '${USER_PANEL_DIR}/launcher-4/firefox-esr.desktop'"
fi

echo "[4/4] LightDM greeter configuration:"
if [[ -f /etc/lightdm/lightdm-gtk-greeter.conf ]] || [[ "$MODE" == "dry-run" ]]; then
  run_cmd "sudo cp '${CONFIG_DIR}/lightdm-gtk-greeter.conf' /etc/lightdm/lightdm-gtk-greeter.conf"
fi

echo "Done (mode=${MODE}). Theme=Fluent-round-Light-compact, Icons=Papirus, Compositor=OFF."
