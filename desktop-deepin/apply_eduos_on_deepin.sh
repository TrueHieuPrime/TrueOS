#!/usr/bin/env bash
set -euo pipefail

# TrueOS — Overlay & Hardware Optimizer for Deepin OS 23.1 (DDE Dark + Google Sans + TrueCode IDE)
# Target lab hardware: Intel Core i3-7100 | 4GB DDR4 RAM | 1TB SATA HDD
# Usage: apply_eduos_on_deepin.sh [--dry-run | --apply]

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
MODE="dry-run"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) MODE="dry-run"; shift ;;
    --apply) MODE="apply"; shift ;;
    -h|--help)
      echo "Usage: apply_eduos_on_deepin.sh [--dry-run | --apply]"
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

echo "=== TrueOS (Powered by Deepin) Overlay [mode=${MODE}] ==="
echo "[1/5] Install TrueOS Rust binaries & standalone TrueOS Store into /opt/trueos:"
run_cmd "sudo mkdir -p /opt/trueos /usr/local/bin /usr/local/share/fonts/google-sans /etc/fonts/conf.d"
run_cmd "sudo ln -sfn /opt/trueos /opt/eduos"
run_cmd "sudo cp '${REPO_ROOT}/target/release/edu-exe-runner' /usr/local/bin/edu-exe-runner || true"
run_cmd "sudo cp '${REPO_ROOT}/target/release/focus-guard' /usr/local/bin/focus-guard || true"
run_cmd "sudo rsync -a --exclude '__pycache__' --exclude '.runtime' '${REPO_ROOT}/edu-store-web' /opt/trueos/"
run_cmd "sudo rsync -a '${REPO_ROOT}/config' '${REPO_ROOT}/desktop-winlike' /opt/trueos/"

echo "[2/5] Install Google Sans & Google Sans Code fonts system-wide:"
run_cmd "sudo cp '${REPO_ROOT}/edu-store-web/public/fonts/'GoogleSans*.ttf /usr/local/share/fonts/google-sans/"
run_cmd "sudo fc-cache -f || true"

echo "[3/5] Configure DDE Dark Mode, Google Sans, Efficient Dock, XRender & Vietnamese locale:"
run_cmd "gsettings set com.deepin.dde.appearance standard-font 'Google Sans' || true"
run_cmd "gsettings set com.deepin.dde.appearance monospace-font 'Google Sans Code' || true"
run_cmd "gsettings set com.deepin.dde.appearance gtk-theme 'deepin-dark' || true"
run_cmd "gsettings set com.deepin.dde.dock display-mode 'efficient' || true"
run_cmd "gsettings set com.deepin.dde.dock position 'bottom' || true"
run_cmd "gsettings set com.deepin.dde.appearance opacity 1.0 || true"

echo "[4/5] Register .exe handler, TrueOS Store, Focus Guard & TrueCode IDE entries:"
run_cmd "sudo cp '${REPO_ROOT}/demo-kit/desktop/eduos-exe-handler.desktop' /usr/share/applications/"
run_cmd "sudo cp '${REPO_ROOT}/demo-kit/desktop/edu-store.desktop' /usr/share/applications/"
run_cmd "sudo cp '${REPO_ROOT}/demo-kit/desktop/eduos-focus-guard.desktop' /usr/share/applications/"
run_cmd "sudo cp '${REPO_ROOT}/demo-kit/desktop/eduos-ide.desktop' /usr/share/applications/"
run_cmd "sudo update-desktop-database /usr/share/applications || true"

echo "[5/5] Apply i3-7100 / 4GB RAM / 1TB HDD optimizer:"
run_cmd "bash '${REPO_ROOT}/desktop-winlike/scripts/optimize_lab_hardware.sh' --${MODE}"

echo "Done (mode=${MODE}). TrueOS Powered by Deepin (Dark + Google Sans + TrueCode IDE) ready."
