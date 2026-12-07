#!/usr/bin/env sh
set -eu

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
REPO_ROOT="$(CDPATH= cd -- "$SCRIPT_DIR/../.." && pwd)"
RUNTIME_DIR="$REPO_ROOT/demo-kit/.demo_runtime"
STATE_DIR="$RUNTIME_DIR/focus_state"
PREFIX_ROOT="$RUNTIME_DIR/prefixes"
DESKTOP_DIR="$RUNTIME_DIR/applications"
POLICY_FILE="$REPO_ROOT/config/focus_policy.toml"
SAMPLE_EXE="$REPO_ROOT/demo-kit/assets/sample_app/GeoGebra_VN_Setup.exe"
ASSISTANT_PY="$REPO_ROOT/demo-kit/scripts/trueedu_assistant.py"
SUMMARY_JSON="$REPO_ROOT/ai-kaggle/artifacts/benchmark_summary.json"

FAST_MODE=0
DELAY_SEC=1

for arg in "$@"; do
    case "$arg" in
        --fast|--no-pause)
            FAST_MODE=1
            DELAY_SEC=0
            ;;
        --delay=*)
            DELAY_SEC="${arg#*=}"
            ;;
    esac
done

pause_step() {
    if [ "$FAST_MODE" -eq 0 ] && [ "$DELAY_SEC" -gt 0 ]; then
        sleep "$DELAY_SEC"
    fi
}

find_bin() {
    name="$1"
    for candidate in \
        "$REPO_ROOT/target/release/$name" \
        "$REPO_ROOT/target/release/$name.exe" \
        "$REPO_ROOT/target/debug/$name" \
        "$REPO_ROOT/target/debug/$name.exe" \
        "/usr/local/bin/$name"
    do
        if [ -f "$candidate" ]; then
            printf '%s\n' "$candidate"
            return 0
        fi
    done
    return 1
}

PYTHON_BIN=""
if command -v python3 >/dev/null 2>&1; then
    PYTHON_BIN="python3"
elif command -v python >/dev/null 2>&1; then
    PYTHON_BIN="python"
else
    echo "[TrueEdu] Loi: Khong tim thay Python (python3/python)." >&2
    exit 1
fi

if ! find_bin "trueedu-focus-guard" >/dev/null 2>&1 || ! find_bin "trueedu-exe-runner" >/dev/null 2>&1; then
    echo "[TrueEdu] Chua co binary Rust, dang bien dich bang cargo build --workspace ..."
    (cd "$REPO_ROOT" && cargo build --workspace)
fi

FOCUS_BIN="$(find_bin "trueedu-focus-guard")"
RUNNER_BIN="$(find_bin "trueedu-exe-runner")"

if [ ! -f "$SAMPLE_EXE" ]; then
    echo "[TrueEdu] Tao file .exe mau an toan (MZ header) tai $SAMPLE_EXE ..."
    "$PYTHON_BIN" -c '
import pathlib, sys
p = pathlib.Path(sys.argv[1])
p.parent.mkdir(parents=True, exist_ok=True)
payload = b"MZ\x90\x00TrueEdu Harmless Test Fixture (Not Executable Code)\r\n"
p.write_bytes(payload.ljust(128, b"\x00"))
' "$SAMPLE_EXE"
fi

rm -rf "$RUNTIME_DIR"
mkdir -p "$STATE_DIR" "$PREFIX_ROOT" "$DESKTOP_DIR"

echo "========================================================================"
echo "  TRUEEDU OS PROTOTYPE DEMO (ZERO-TERMINAL) - THPT XUAN PHUONG"
echo "========================================================================"
echo "Sandbox Runtime : $RUNTIME_DIR"
echo "Focus Guard Bin : $FOCUS_BIN"
echo "Exe Runner Bin  : $RUNNER_BIN"
echo "TrueEdu Hub Web : python3 $REPO_ROOT/web-portal/trueedu_hub.py --open"
echo ""

echo "------------------------------------------------------------------------"
echo "BUOC 1: BAT PHIEN HOC TAP & CHONG XAO NHANG (trueedu-focus-guard)"
echo "------------------------------------------------------------------------"
"$FOCUS_BIN" start --subject "Toán 12" --minutes 45 --state-dir "$STATE_DIR" --dry-run
echo ""
"$FOCUS_BIN" status --state-dir "$STATE_DIR"
echo ""
echo "[Kiem tra cac muc tieu trong gio hoc]"
for target in "tiktok.com" "LeagueClient.exe" "facebook.com" "olm.vn" "GeoGebra.exe"; do
    "$FOCUS_BIN" check-target "$target" --config "$POLICY_FILE" --state-dir "$STATE_DIR" --dry-run
done
echo ""
"$FOCUS_BIN" logs --state-dir "$STATE_DIR" --limit 10
pause_step

echo ""
echo "------------------------------------------------------------------------"
echo "BUOC 2: CHAY FILE .EXE TRONG SANDBOX & SINH SHORTCUT (trueedu-exe-runner)"
echo "------------------------------------------------------------------------"
"$RUNNER_BIN" "$SAMPLE_EXE" \
    --dry-run \
    --win-version win10 \
    --prefix-root "$PREFIX_ROOT" \
    --desktop-dir "$DESKTOP_DIR"
echo ""
echo "[Noi dung file .desktop shortcut da sinh]"
cat "$DESKTOP_DIR/trueedu-geogebra-vn-setup.desktop"
echo ""
echo "[Kiem thu bao mat chong Path Traversal: ../malicious.exe]"
if "$RUNNER_BIN" "../malicious.exe" --dry-run --prefix-root "$PREFIX_ROOT" --desktop-dir "$DESKTOP_DIR" 2>&1; then
    echo "[!] Canh bao: path traversal khong bi chan!" >&2
    exit 1
else
    echo "[OK] He thong da tu choi duong dan khong an toan thanh cong."
fi
pause_step

echo ""
echo "------------------------------------------------------------------------"
echo "BUOC 3: TRO LY AI TIENG VIET & SO LIEU BENCHMARK KAGGLE/EDGE"
echo "------------------------------------------------------------------------"
"$PYTHON_BIN" "$ASSISTANT_PY" --demo --runtime-dir "$RUNTIME_DIR" --summary-path "$SUMMARY_JSON"

echo ""
echo "------------------------------------------------------------------------"
echo "DON DEP PHIEN DEMO"
echo "------------------------------------------------------------------------"
"$FOCUS_BIN" stop --state-dir "$STATE_DIR" --reason "Hoan thanh video demo TrueEdu" --dry-run
echo ""
echo "[HOAN TAT] Demo 3 buoc TrueEdu OS da chay thanh cong!"
