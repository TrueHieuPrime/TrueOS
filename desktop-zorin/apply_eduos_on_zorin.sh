#!/usr/bin/env bash
set -euo pipefail

# EduOS — Overlay & Hardware Optimizer for Zorin OS 17 Core (GNOME + Zorin Taskbar/Menu)
# Target lab hardware: Intel Core i3-7100 | 4GB DDR4 RAM | 1TB SATA HDD
# Usage: apply_eduos_on_zorin.sh [--dry-run | --apply]

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
MODE="dry-run"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) MODE="dry-run"; shift ;;
    --apply) MODE="apply"; shift ;;
    -h|--help)
      echo "Usage: apply_eduos_on_zorin.sh [--dry-run | --apply]"
      exit 0
      ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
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

echo "=== EduOS Overlay for Zorin OS 17 Core (mode=${MODE}) ==="
echo "[1/4] Install EduOS binaries & standalone Edu Store into /opt/eduos:"
run_cmd "sudo mkdir -p /opt/eduos /usr/local/bin"
run_cmd "sudo cp '${REPO_ROOT}/target/release/edu-exe-runner' /usr/local/bin/edu-exe-runner || true"
run_cmd "sudo cp '${REPO_ROOT}/target/release/focus-guard' /usr/local/bin/focus-guard || true"
run_cmd "sudo rsync -a --exclude '__pycache__' --exclude '.runtime' '${REPO_ROOT}/edu-store-web' /opt/eduos/"
run_cmd "sudo rsync -a '${REPO_ROOT}/config' '${REPO_ROOT}/desktop-winlike' /opt/eduos/"

echo "[2/4] Apply Zorin OS GNOME dconf tuning (EduOS Bloom wallpaper, crisp low-RAM animations):"
run_cmd "gsettings set org.gnome.desktop.interface enable-animations false || true"
run_cmd "gsettings set org.gnome.desktop.background picture-uri 'file:///usr/share/backgrounds/eduos-bloom-light.png' || true"
run_cmd "gsettings set org.gnome.desktop.background picture-uri-dark 'file:///usr/share/backgrounds/eduos-bloom-dark.png' || true"

echo "[3/4] Register .exe double-click handler & Edu Store desktop entries:"
run_cmd "sudo cp '${REPO_ROOT}/demo-kit/desktop/eduos-exe-handler.desktop' /usr/share/applications/"
run_cmd "sudo cp '${REPO_ROOT}/demo-kit/desktop/edu-store.desktop' /usr/share/applications/"
run_cmd "sudo cp '${REPO_ROOT}/demo-kit/desktop/eduos-focus-guard.desktop' /usr/share/applications/"
run_cmd "sudo update-desktop-database /usr/share/applications || true"

echo "[4/4] Apply i3-7100 / 4GB RAM / 1TB HDD optimizer:"
run_cmd "bash '${REPO_ROOT}/desktop-winlike/scripts/optimize_lab_hardware.sh' --${MODE}"

echo "Done (mode=${MODE}). Zorin OS 17 Core + EduOS ready."
