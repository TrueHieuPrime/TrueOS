#!/usr/bin/env sh
set -eu

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
DEFAULT_PROFILE="$SCRIPT_DIR/../config/trueedu_profile.json"
PROFILE_PATH="${1:-$DEFAULT_PROFILE}"

if [ ! -f "$PROFILE_PATH" ]; then
    echo "[TrueEdu Profile] Khong tim thay file profile: $PROFILE_PATH" >&2
    exit 0
fi

CONFIG_DIR="${HOME:-.}/.config/trueedu"
mkdir -p "$CONFIG_DIR"

PYTHON_BIN=""
if command -v python3 >/dev/null 2>&1; then
    PYTHON_BIN="python3"
elif command -v python >/dev/null 2>&1; then
    PYTHON_BIN="python"
fi

if [ -n "$PYTHON_BIN" ]; then
    "$PYTHON_BIN" - "$PROFILE_PATH" "$CONFIG_DIR" <<'PYEOF'
import json
import pathlib
import sys

profile_path = pathlib.Path(sys.argv[1])
config_dir = pathlib.Path(sys.argv[2])
data = json.loads(profile_path.read_text(encoding="utf-8"))

wine = data.get("wine", {})
env_lines = [
    f"TRUEEDU_WIN_VERSION={wine.get('windows_version', 'win10')}",
    f"TRUEEDU_WINE_DPI={int(wine.get('dpi', 96))}",
    f"LANG={wine.get('locale', 'vi_VN.UTF-8')}",
    f"LC_ALL={wine.get('locale', 'vi_VN.UTF-8')}",
]
(config_dir / "wine.env").write_text("\n".join(env_lines) + "\n", encoding="utf-8")

bookmarks = data.get("browser", {}).get("quick_links", [])
(config_dir / "bookmarks.json").write_text(
    json.dumps(bookmarks, ensure_ascii=False, indent=2),
    encoding="utf-8",
)
PYEOF
fi

if command -v xfconf-query >/dev/null 2>&1 && [ -n "${DISPLAY:-}" ] && [ -n "$PYTHON_BIN" ]; then
    FONT_DPI="$("$PYTHON_BIN" -c "import json,sys; d=json.load(open(sys.argv[1])); print(int(96 * d.get('appearance',{}).get('font_scale',100) / 100))" "$PROFILE_PATH" 2>/dev/null || echo 96)"
    THEME_MODE="$("$PYTHON_BIN" -c "import json,sys; d=json.load(open(sys.argv[1])); print(d.get('appearance',{}).get('theme','midnight'))" "$PROFILE_PATH" 2>/dev/null || echo midnight)"
    xfconf-query -c xsettings -p /Xft/DPI -n -t int -s "$FONT_DPI" >/dev/null 2>&1 || true

    if [ "$THEME_MODE" = "daylight" ]; then
        GTK_THEME="Fluent-round-Light-compact"
        ICON_THEME="Fluent"
        WALLPAPER="/usr/share/backgrounds/trueedu-wallpaper-light.png"
    else
        GTK_THEME="Fluent-round-Dark-compact"
        ICON_THEME="Fluent-dark"
        WALLPAPER="/usr/share/backgrounds/trueedu-wallpaper-dark.png"
    fi

    xfconf-query -c xsettings -p /Net/ThemeName -n -t string -s "$GTK_THEME" >/dev/null 2>&1 || true
    xfconf-query -c xsettings -p /Net/IconThemeName -n -t string -s "$ICON_THEME" >/dev/null 2>&1 || true
    xfconf-query -c xfwm4 -p /general/theme -n -t string -s "$GTK_THEME" >/dev/null 2>&1 || true

    if [ -f "$WALLPAPER" ]; then
        for mon in monitorVirtual-1 monitorVirtual1 monitor0 monitorHDMI-1 monitorDP-1; do
            xfconf-query -c xfce4-desktop -p "/backdrop/screen0/$mon/workspace0/last-image" -n -t string -s "$WALLPAPER" >/dev/null 2>&1 || true
        done
    fi
fi

echo "[TrueEdu Profile] Da dong bo giao dien Fluent & Wine vao $CONFIG_DIR"
