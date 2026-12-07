#!/usr/bin/env bash
set -euo pipefail

# EduOS 3-Step End-to-End Demo Script (Zero-AI, Zero-Terminal Workflow, i3-7100/4GB/HDD Optimized)
# Usage: ./scripts/run_demo.sh [--fast]

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${REPO_ROOT}"

FAST_MODE="false"
if [[ "${1:-}" == "--fast" ]]; then
  FAST_MODE="true"
fi

DEMO_RUNTIME="${REPO_ROOT}/demo-kit/.demo_runtime"
rm -rf "${DEMO_RUNTIME}"
mkdir -p "${DEMO_RUNTIME}/state" "${DEMO_RUNTIME}/prefixes" "${DEMO_RUNTIME}/applications"

CARGO_BIN="${CARGO:-cargo}"
if [[ -x "${REPO_ROOT}/target/debug/focus-guard" && -x "${REPO_ROOT}/target/debug/edu-exe-runner" ]]; then
  FG_BIN="${REPO_ROOT}/target/debug/focus-guard"
  RUNNER_BIN="${REPO_ROOT}/target/debug/edu-exe-runner"
else
  echo "[Build] Dang bien dich edu-exe-runner & focus-guard..."
  "${CARGO_BIN}" build --workspace
  FG_BIN="${REPO_ROOT}/target/debug/focus-guard"
  RUNNER_BIN="${REPO_ROOT}/target/debug/edu-exe-runner"
fi

SAMPLE_EXE="${REPO_ROOT}/demo-kit/assets/sample_app/GeoGebra_VN_Setup.exe"
POLICY_CFG="${REPO_ROOT}/config/focus_policy.toml"
PYTHON_BIN="$(command -v python3 || command -v python)"

banner() {
  echo ""
  echo "=================================================================="
  echo " $1"
  echo "=================================================================="
}

banner "BUOC 1/3: Focus Guard + Cooldown giam ghi HDD 1TB"
"${FG_BIN}" start --subject "Toan - Hinh hoc 11" --minutes 45 --state-dir "${DEMO_RUNTIME}/state" --dry-run --json
echo "[1a] Kiem tra ten mien giai tri lan 1 (ghi 1 ban ghi log):"
"${FG_BIN}" check-target "facebook.com" --config "${POLICY_CFG}" --state-dir "${DEMO_RUNTIME}/state" --log-blocks-only --dry-run --json
echo "[1b] Kiem tra lap lai ngay trong 30s (cooldown chan ghi trung ra HDD):"
"${FG_BIN}" check-target "facebook.com" --config "${POLICY_CFG}" --state-dir "${DEMO_RUNTIME}/state" --log-blocks-only --dry-run --json
echo "[1c] Kiem tra trang hoc tap duoc phep:"
"${FG_BIN}" check-target "geogebra.org" --config "${POLICY_CFG}" --state-dir "${DEMO_RUNTIME}/state" --log-blocks-only --dry-run --json
"${FG_BIN}" status --state-dir "${DEMO_RUNTIME}/state" --json
"${FG_BIN}" logs --state-dir "${DEMO_RUNTIME}/state" --limit 5 --json
"${FG_BIN}" stop --state-dir "${DEMO_RUNTIME}/state" --reason "Ket thuc tiet hoc demo" --dry-run --json

banner "BUOC 2/3: edu-exe-runner (--low-ram) + Idempotent HDD Write + Anti-Traversal"
echo "[2a] Chay lan 1 (tao prefix co lap + sinh file .desktop):"
"${RUNNER_BIN}" "${SAMPLE_EXE}" --dry-run --low-ram \
  --prefix-root "${DEMO_RUNTIME}/prefixes" \
  --desktop-dir "${DEMO_RUNTIME}/applications" --json
echo "[2b] Chay lan 2 (bo qua ghi trung len HDD 1TB):"
"${RUNNER_BIN}" "${SAMPLE_EXE}" --dry-run --low-ram \
  --prefix-root "${DEMO_RUNTIME}/prefixes" \
  --desktop-dir "${DEMO_RUNTIME}/applications" --json
echo "[2c] Kiem thu chan path traversal (../../evil.exe):"
set +e
"${RUNNER_BIN}" "../../evil.exe" --dry-run --prefix-root "${DEMO_RUNTIME}/prefixes" --desktop-dir "${DEMO_RUNTIME}/applications"
TRAVERSAL_CODE=$?
set -e
if [[ "${TRAVERSAL_CODE}" -eq 0 ]]; then
  echo "[LOI] Path traversal khong bi chan!" >&2
  exit 1
fi
echo "[OK] Path traversal bi chan an toan (exit=${TRAVERSAL_CODE})."

banner "BUOC 3/3: Edu Store Web App + Windows Preview (/desktop) + Toi uu i3-7100/4GB/HDD"
"${PYTHON_BIN}" "${REPO_ROOT}/edu-store-web/server.py" --check
bash "${REPO_ROOT}/desktop-winlike/scripts/optimize_lab_hardware.sh" --dry-run

if [[ "${FAST_MODE}" == "false" ]]; then
  echo ""
  echo "De mo thu giao dien Edu Store & EduOS Desktop tren trinh duyet:"
  echo "  python3 edu-store-web/server.py --port 8090"
  echo "  Sau do truy cap http://127.0.0.1:8090/desktop"
fi

echo ""
echo "[DEMO COMPLETE] Toan bo 3 buoc EduOS da chay va kiem thu thanh cong."
