#!/usr/bin/env bash
set -euo pipefail

# EduOS — Hardware Optimization Script for School Computer Labs
# Target spec: Intel Core i3-7100 | 4GB DDR4 RAM | 1TB SATA HDD
# Goals:
#   1. Enable zram swap (50% RAM, zstd) so 4GB stays responsive under multi-tab browser + Wine.
#   2. Tune sysctl swappiness=15 and batch dirty writeback on HDD to cut seek storms.
#   3. Switch systemd-journald to volatile RAM storage (max 32MB) to avoid small continuous disk writes.

MODE="dry-run"
SYSCTL_FILE="/etc/sysctl.d/99-eduos-lab-hdd.conf"
JOURNALD_DROPIN_DIR="/etc/systemd/journald.conf.d"
JOURNALD_DROPIN_FILE="${JOURNALD_DROPIN_DIR}/99-eduos-volatile.conf"
ZRAM_CONF="/etc/systemd/zram-generator.conf"

usage() {
  cat <<'EOF'
Usage: optimize_lab_hardware.sh [--dry-run | --apply]

Options:
  --dry-run   Show hardware optimization actions without modifying OS files (default).
  --apply     Write zram, sysctl, and journald configs for i3-7100 + 4GB RAM + 1TB HDD.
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

SYSCTL_CONTENT="# EduOS hardware tuning for Intel i3-7100 + 4GB DDR4 + 1TB SATA HDD
vm.swappiness=15
vm.vfs_cache_pressure=75
vm.dirty_ratio=15
vm.dirty_background_ratio=5
vm.dirty_writeback_centisecs=1500
vm.page-cluster=0
"

JOURNALD_CONTENT="[Journal]
Storage=volatile
RuntimeMaxUse=32M
RuntimeMaxFileSize=4M
SyncIntervalSec=120s
"

ZRAM_CONTENT="[zram0]
zram-size = ram / 2
compression-algorithm = zstd
swap-priority = 100
"

echo "=== EduOS Hardware Optimizer (i3-7100 / 4GB RAM / 1TB HDD) [mode=${MODE}] ==="

if [[ "$MODE" == "dry-run" ]]; then
  echo "[dry-run] 1. Would install systemd-zram-generator / zram-tools and write ${ZRAM_CONF}:"
  printf '%s\n' "${ZRAM_CONTENT}" | sed 's/^/    /'
  echo "[dry-run] 2. Would write ${SYSCTL_FILE} and run 'sudo sysctl --system':"
  printf '%s\n' "${SYSCTL_CONTENT}" | sed 's/^/    /'
  echo "[dry-run] 3. Would write ${JOURNALD_DROPIN_FILE} and restart systemd-journald:"
  printf '%s\n' "${JOURNALD_CONTENT}" | sed 's/^/    /'
  echo "[dry-run] 4. Recommended /etc/fstab mount option for 1TB HDD: 'noatime,commit=60'"
  echo "[dry-run] 5. EduOS Wine & FocusGuard runtime defaults: WINEDEBUG=-all, MESA_GLSL_CACHE_DISABLE=1, log_cooldown_secs=30"
else
  if command -v apt-get >/dev/null 2>&1; then
    sudo apt-get install -y systemd-zram-generator || sudo apt-get install -y zram-tools || true
  fi
  printf '%s' "${ZRAM_CONTENT}" | sudo tee "${ZRAM_CONF}" >/dev/null
  printf '%s' "${SYSCTL_CONTENT}" | sudo tee "${SYSCTL_FILE}" >/dev/null
  sudo mkdir -p "${JOURNALD_DROPIN_DIR}"
  printf '%s' "${JOURNALD_CONTENT}" | sudo tee "${JOURNALD_DROPIN_FILE}" >/dev/null
  sudo sysctl --system
  sudo systemctl restart systemd-journald || true
  sudo systemctl daemon-reload || true
  echo "[apply] Hardware optimization applied successfully."
fi
