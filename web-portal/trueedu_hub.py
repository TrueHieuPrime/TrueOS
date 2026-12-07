#!/usr/bin/env python3
"""TrueEdu Hub — Default Student Portal, Study App Updater & Deep Customizer.

Zero external Python dependencies required (stdlib http.server + tomllib).
Automatically integrates with trueedu-focus-guard, trueedu-exe-runner, and the
Vietnamese AI classifier when available.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from typing import Any
from urllib.parse import urlparse
import urllib.request
import webbrowser

try:
    import tomllib  # Python 3.11+
except Exception:
    tomllib = None  # type: ignore


SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
DEMO_SCRIPTS_DIR = REPO_ROOT / "demo-kit" / "scripts"


@dataclass
class HubPaths:
    repo_root: Path
    profile_path: Path
    policy_path: Path
    catalog_path: Path
    installed_path: Path
    runtime_dir: Path
    state_dir: Path
    prefix_root: Path
    desktop_dir: Path
    artifacts_dir: Path
    sample_exe: Path
    apply_script: Path


def default_paths() -> HubPaths:
    runtime_dir = REPO_ROOT / "web-portal" / ".runtime"
    return HubPaths(
        repo_root=REPO_ROOT,
        profile_path=REPO_ROOT / "config" / "trueedu_profile.json",
        policy_path=REPO_ROOT / "config" / "focus_policy.toml",
        catalog_path=REPO_ROOT / "config" / "study_apps_catalog.json",
        installed_path=runtime_dir / "installed_apps.json",
        runtime_dir=runtime_dir,
        state_dir=runtime_dir / "focus_state",
        prefix_root=runtime_dir / "prefixes",
        desktop_dir=runtime_dir / "applications",
        artifacts_dir=REPO_ROOT / "ai-kaggle" / "artifacts",
        sample_exe=REPO_ROOT / "demo-kit" / "assets" / "sample_app" / "GeoGebra_VN_Setup.exe",
        apply_script=REPO_ROOT / "web-portal" / "trueedu-apply-profile.sh",
    )


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def find_rust_binary(name: str, repo_root: Path = REPO_ROOT) -> Path:
    env_key = "TRUEEDU_FOCUS_BIN" if name == "trueedu-focus-guard" else "TRUEEDU_RUNNER_BIN"
    if os.environ.get(env_key):
        cand = Path(os.environ[env_key])
        if cand.exists():
            return cand

    exe_suffix = ".exe" if os.name == "nt" else ""
    for profile in ("release", "debug"):
        cand = repo_root / "target" / profile / f"{name}{exe_suffix}"
        if cand.exists():
            return cand

    for sys_cand in (Path("/usr/local/bin") / name, Path("/usr/bin") / name):
        if sys_cand.exists():
            return sys_cand

    found = shutil.which(name) or shutil.which(f"{name}{exe_suffix}")
    if found:
        return Path(found)

    raise FileNotFoundError(f"Khong tim thay binary '{name}'. Hay chay 'cargo build --workspace'.")


def run_rust_json(argv: list[str]) -> tuple[int, Any]:
    proc = subprocess.run(
        argv,
        shell=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    text = proc.stdout.strip() or proc.stderr.strip()
    try:
        return proc.returncode, json.loads(text)
    except json.JSONDecodeError:
        return proc.returncode, {"raw": text, "exit_code": proc.returncode}


def load_policy_dict(policy_path: Path) -> dict[str, Any]:
    raw = policy_path.read_text(encoding="utf-8")
    if tomllib is not None:
        return tomllib.loads(raw)
    # Minimal fallback parser for simple key = value / arrays
    data: dict[str, Any] = {
        "policy_name": "TrueEdu Policy",
        "strict_mode": False,
        "whitelist_processes": [],
        "whitelist_domains": [],
        "blacklist_processes": [],
        "blacklist_domains": [],
    }
    m_name = re.search(r'policy_name\s*=\s*"([^"]*)"', raw)
    if m_name:
        data["policy_name"] = m_name.group(1)
    m_strict = re.search(r"strict_mode\s*=\s*(true|false)", raw)
    if m_strict:
        data["strict_mode"] = m_strict.group(1) == "true"
    for key in (
        "whitelist_processes",
        "whitelist_domains",
        "blacklist_processes",
        "blacklist_domains",
    ):
        m_arr = re.search(rf"{key}\s*=\s*\[(.*?)\]", raw, flags=re.S)
        if m_arr:
            data[key] = re.findall(r'"([^"]+)"', m_arr.group(1))
    return data


def clean_str_list(items: Any) -> list[str]:
    if not isinstance(items, list):
        return []
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        s = str(item).strip().lower()
        if s and s not in seen:
            seen.add(s)
            out.append(s)
    return out


def format_toml_array(name: str, items: list[str]) -> str:
    if not items:
        return f"{name} = []"
    lines = [f"{name} = ["]
    for idx, val in enumerate(items):
        comma = "," if idx < len(items) - 1 else ""
        lines.append(f"  {json.dumps(val, ensure_ascii=False)}{comma}")
    lines.append("]")
    return "\n".join(lines)


def save_policy_toml(policy_path: Path, payload: dict[str, Any]) -> dict[str, Any]:
    clean = {
        "policy_name": str(payload.get("policy_name", "TrueEdu Custom Study Policy")).strip()
        or "TrueEdu Custom Study Policy",
        "strict_mode": bool(payload.get("strict_mode", False)),
        "whitelist_processes": clean_str_list(payload.get("whitelist_processes", [])),
        "whitelist_domains": clean_str_list(payload.get("whitelist_domains", [])),
        "blacklist_processes": clean_str_list(payload.get("blacklist_processes", [])),
        "blacklist_domains": clean_str_list(payload.get("blacklist_domains", [])),
    }

    toml_text = "\n\n".join(
        [
            "\n".join(
                [
                    f"policy_name = {json.dumps(clean['policy_name'], ensure_ascii=False)}",
                    f"strict_mode = {'true' if clean['strict_mode'] else 'false'}",
                ]
            ),
            format_toml_array("whitelist_processes", clean["whitelist_processes"]),
            format_toml_array("whitelist_domains", clean["whitelist_domains"]),
            format_toml_array("blacklist_processes", clean["blacklist_processes"]),
            format_toml_array("blacklist_domains", clean["blacklist_domains"]),
        ]
    ) + "\n"

    if tomllib is not None:
        tomllib.loads(toml_text)

    policy_path.parent.mkdir(parents=True, exist_ok=True)
    policy_path.write_text(toml_text, encoding="utf-8")
    return clean


POLICY_PRESETS: dict[str, dict[str, Any]] = {
    "strict_thpt": {
        "policy_name": "TrueEdu Strict Exam Mode (THPT Xuan Phuong)",
        "strict_mode": True,
        "whitelist_processes": [
            "geogebra", "geogebra.exe", "libreoffice", "soffice.bin",
            "anki", "okular", "trueedu-exe-runner", "trueedu-exe-runner.exe",
            "thonny", "python", "python3"
        ],
        "whitelist_domains": [
            "olm.vn", "hocmai.vn", "vio.edu.vn", "khanacademy.org",
            "desmos.com", "geogebra.org", "vi.wikipedia.org", "classroom.google.com"
        ],
        "blacklist_processes": [
            "steam", "steam.exe", "leagueclient", "leagueclient.exe",
            "valorant", "riotclientservices", "garena", "discord",
            "discord.exe", "epicgameslauncher", "robloxplayerbeta"
        ],
        "blacklist_domains": [
            "tiktok.com", "facebook.com", "fb.com", "instagram.com",
            "youtube.com", "twitch.tv", "netflix.com", "shopee.vn",
            "garena.vn", "reddit.com", "x.com", "twitter.com", "zingmp3.vn"
        ],
    },
    "balanced": {
        "policy_name": "TrueEdu Default Study Policy (THPT Xuan Phuong)",
        "strict_mode": False,
        "whitelist_processes": [
            "geogebra", "geogebra.exe", "libreoffice", "soffice.bin",
            "code", "code.exe", "anki", "obsidian", "okular", "evince",
            "trueedu-exe-runner", "trueedu-exe-runner.exe", "thonny",
            "stellarium", "python", "python3"
        ],
        "whitelist_domains": [
            "olm.vn", "hocmai.vn", "vio.edu.vn", "khanacademy.org",
            "desmos.com", "geogebra.org", "wikipedia.org", "vi.wikipedia.org",
            "docs.python.org", "rust-lang.org", "kaggle.com",
            "classroom.google.com", "edu.youtube.com"
        ],
        "blacklist_processes": [
            "steam", "steam.exe", "leagueclient", "leagueclient.exe",
            "valorant", "riotclientservices", "garena", "discord",
            "discord.exe", "epicgameslauncher", "robloxplayerbeta"
        ],
        "blacklist_domains": [
            "tiktok.com", "facebook.com", "fb.com", "instagram.com",
            "youtube.com", "twitch.tv", "netflix.com", "shopee.vn",
            "garena.vn", "reddit.com", "x.com", "twitter.com", "zingmp3.vn"
        ],
    },
    "stem_dev": {
        "policy_name": "TrueEdu STEM & Lap Trinh Mode",
        "strict_mode": False,
        "whitelist_processes": [
            "geogebra", "geogebra.exe", "code", "code.exe", "thonny",
            "stellarium", "python", "python3", "cargo", "rustc",
            "trueedu-exe-runner", "trueedu-exe-runner.exe", "obsidian", "okular"
        ],
        "whitelist_domains": [
            "olm.vn", "khanacademy.org", "desmos.com", "geogebra.org",
            "github.com", "stackoverflow.com", "vnoj.info", "codeforces.com",
            "docs.python.org", "pypi.org", "rust-lang.org", "crates.io",
            "kaggle.com", "wikipedia.org", "edu.youtube.com"
        ],
        "blacklist_processes": [
            "steam", "steam.exe", "leagueclient", "leagueclient.exe",
            "valorant", "riotclientservices", "garena", "epicgameslauncher",
            "robloxplayerbeta"
        ],
        "blacklist_domains": [
            "tiktok.com", "facebook.com", "fb.com", "instagram.com",
            "twitch.tv", "netflix.com", "shopee.vn", "garena.vn"
        ],
    },
}


def load_installed_state(paths: HubPaths) -> dict[str, Any]:
    if not paths.installed_path.exists():
        return {"installed": {}, "history": []}
    return json.loads(paths.installed_path.read_text(encoding="utf-8"))


def save_installed_state(paths: HubPaths, state: dict[str, Any]) -> None:
    paths.installed_path.parent.mkdir(parents=True, exist_ok=True)
    paths.installed_path.write_text(
        json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def enrich_catalog(paths: HubPaths) -> dict[str, Any]:
    catalog = json.loads(paths.catalog_path.read_text(encoding="utf-8"))
    inst_state = load_installed_state(paths)
    overrides = inst_state.get("installed", {})
    enriched_apps: list[dict[str, Any]] = []
    updates_available = 0

    for app in catalog.get("apps", []):
        app_copy = dict(app)
        app_id = app_copy["id"]
        if app_id in overrides:
            app_copy["installed_version"] = overrides[app_id].get("version")
            app_copy["last_updated_at"] = overrides[app_id].get("updated_at")

        inst_v = app_copy.get("installed_version")
        lat_v = app_copy.get("latest_version")
        if not inst_v:
            status = "not_installed"
        elif inst_v != lat_v:
            status = "update_available"
            updates_available += 1
        else:
            status = "installed"
        app_copy["status"] = status
        enriched_apps.append(app_copy)

    catalog["apps"] = enriched_apps
    catalog["updates_available"] = updates_available
    catalog["history"] = inst_state.get("history", [])[-15:]
    return catalog


def check_updates(paths: HubPaths, profile: dict[str, Any]) -> dict[str, Any]:
    catalog = json.loads(paths.catalog_path.read_text(encoding="utf-8"))
    feed_url = (
        profile.get("browser", {}).get("update_feed_url")
        or catalog.get("update_feed_url")
        or ""
    ).strip()

    feed_status = "Đã kiểm tra kho gói TrueEdu cục bộ."
    if feed_url.startswith(("http://", "https://")):
        try:
            with urllib.request.urlopen(feed_url, timeout=4) as resp:
                remote = json.loads(resp.read().decode("utf-8"))
                remote_apps = {a["id"]: a for a in remote.get("apps", []) if "id" in a}
                updated_count = 0
                for app in catalog.get("apps", []):
                    r = remote_apps.get(app["id"])
                    if r and r.get("latest_version"):
                        app["latest_version"] = r["latest_version"]
                        updated_count += 1
                catalog["updated_at"] = now_iso()
                paths.catalog_path.write_text(
                    json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8"
                )
                feed_status = f"Đã đồng bộ feed từ xa ({updated_count} gói cập nhật)."
        except Exception as exc:
            feed_status = f"Feed từ xa không phản hồi ({exc}); dùng danh mục offline."

    enriched = enrich_catalog(paths)
    enriched["feed_status"] = feed_status
    return enriched


def ensure_sample_exe(exe_path: Path) -> None:
    if exe_path.exists():
        return
    exe_path.parent.mkdir(parents=True, exist_ok=True)
    payload = b"MZ\x90\x00TrueEdu Harmless Test Fixture (Not Executable Code)\r\n"
    exe_path.write_bytes(payload.ljust(128, b"\x00"))


def install_or_update_app(
    paths: HubPaths,
    app_id: str,
    profile: dict[str, Any],
    allow_live_apt: bool = False,
) -> dict[str, Any]:
    catalog = json.loads(paths.catalog_path.read_text(encoding="utf-8"))
    target_app = next((a for a in catalog.get("apps", []) if a["id"] == app_id), None)
    if target_app is None:
        raise ValueError(f"Khong tim thay ung dung co ma '{app_id}'")

    install_type = target_app.get("install_type", "apt")
    pkg_or_exe = target_app["package_or_exe"]
    wine_cfg = profile.get("wine", {})
    win_ver = str(wine_cfg.get("windows_version", "win10"))
    auto_desktop = bool(wine_cfg.get("auto_create_desktop", True))

    action_detail: Any = {}
    if install_type == "wine_exe":
        bundled = paths.repo_root / "demo-kit" / "assets" / "sample_app" / Path(pkg_or_exe).name
        if bundled.exists():
            exe_target = bundled
        else:
            exe_target = paths.runtime_dir / "staged_exes" / Path(pkg_or_exe).name
            ensure_sample_exe(exe_target)

        runner_bin = str(find_rust_binary("trueedu-exe-runner", paths.repo_root))
        argv = [
            runner_bin,
            str(exe_target),
            "--win-version",
            win_ver,
            "--prefix-root",
            str(paths.prefix_root),
            "--desktop-dir",
            str(paths.desktop_dir),
            "--json",
        ]
        # Never invoke real Wine on tiny <1KB harmless test fixtures
        if exe_target.stat().st_size <= 1024 or not shutil.which("wine64"):
            argv.append("--dry-run")
        if not auto_desktop:
            argv.append("--no-desktop")
        code, runner_out = run_rust_json(argv)
        if code != 0:
            raise RuntimeError(f"trueedu-exe-runner failed: {runner_out}")
        action_detail = runner_out
    elif install_type == "apt":
        if allow_live_apt and os.name == "posix" and shutil.which("apt-get"):
            cmd = ["apt-get", "install", "-y", pkg_or_exe]
            if hasattr(os, "geteuid") and os.geteuid() != 0:
                cmd = ["sudo", "-n"] + cmd
            proc = subprocess.run(
                cmd, shell=False, capture_output=True, text=True, check=False
            )
            action_detail = {
                "mode": "live_apt",
                "command": " ".join(cmd),
                "exit_code": proc.returncode,
                "stdout": proc.stdout[-800:],
                "stderr": proc.stderr[-800:],
            }
            if proc.returncode != 0:
                raise RuntimeError(f"apt-get that bai: {proc.stderr[-400:]}")
        else:
            action_detail = {
                "mode": "dry_run_apt",
                "command": f"sudo apt-get update && sudo apt-get install -y {pkg_or_exe}",
                "note": "Chế độ mô phỏng an toàn trên môi trường không phải root/Linux live.",
            }
    else:
        paths.desktop_dir.mkdir(parents=True, exist_ok=True)
        slug = re.sub(r"[^a-z0-9-]+", "-", app_id.lower()).strip("-") or "web-app"
        desk_file = paths.desktop_dir / f"trueedu-web-{slug}.desktop"
        desk_file.write_text(
            "\n".join(
                [
                    "[Desktop Entry]",
                    "Version=1.0",
                    "Type=Application",
                    f"Name={target_app['name']}",
                    f"Exec=xdg-open {pkg_or_exe}",
                    "Terminal=false",
                    "Categories=Education;",
                    "",
                ]
            ),
            encoding="utf-8",
        )
        action_detail = {"mode": "web_shortcut", "desktop_file": str(desk_file)}

    inst_state = load_installed_state(paths)
    inst_state.setdefault("installed", {})[app_id] = {
        "version": target_app["latest_version"],
        "updated_at": now_iso(),
    }
    history = inst_state.setdefault("history", [])
    history.append(
        {
            "timestamp": now_iso(),
            "app_id": app_id,
            "name": target_app["name"],
            "version": target_app["latest_version"],
            "install_type": install_type,
        }
    )
    inst_state["history"] = history[-30:]
    save_installed_state(paths, inst_state)

    return {
        "ok": True,
        "app_id": app_id,
        "installed_version": target_app["latest_version"],
        "detail": action_detail,
        "catalog": enrich_catalog(paths),
    }


def add_custom_app(paths: HubPaths, payload: dict[str, Any]) -> dict[str, Any]:
    name = str(payload.get("name", "")).strip()
    pkg = str(payload.get("package_or_exe", "")).strip()
    install_type = str(payload.get("install_type", "apt")).strip()
    if not name or not pkg:
        raise ValueError("Can nhap ten ung dung va ten goi/file .exe.")
    if install_type not in ("apt", "wine_exe", "web"):
        raise ValueError("install_type chi ho tro apt, wine_exe hoac web.")

    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:48] or "custom-app"
    catalog = json.loads(paths.catalog_path.read_text(encoding="utf-8"))
    existing_ids = {a["id"] for a in catalog.get("apps", [])}
    app_id = slug
    n = 2
    while app_id in existing_ids:
        app_id = f"{slug}-{n}"
        n += 1

    new_app = {
        "id": app_id,
        "name": name,
        "category": str(payload.get("category", "Tùy biến")).strip() or "Tùy biến",
        "description": str(payload.get("description", "Ứng dụng học tập do người dùng thêm.")).strip(),
        "install_type": install_type,
        "package_or_exe": pkg,
        "latest_version": str(payload.get("latest_version", "1.0.0")).strip() or "1.0.0",
        "installed_version": None,
        "size_mb": int(payload.get("size_mb", 25)),
        "recommended_grades": "Tất cả",
        "homepage_url": str(payload.get("homepage_url", "")).strip(),
    }
    catalog.setdefault("apps", []).append(new_app)
    catalog["updated_at"] = now_iso()
    paths.catalog_path.write_text(
        json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return {"ok": True, "added": new_app, "catalog": enrich_catalog(paths)}


def load_profile(paths: HubPaths) -> dict[str, Any]:
    return json.loads(paths.profile_path.read_text(encoding="utf-8"))


def save_profile(paths: HubPaths, payload: dict[str, Any]) -> dict[str, Any]:
    current = load_profile(paths)
    if "student_name" in payload:
        current["student_name"] = str(payload["student_name"]).strip() or "Học sinh TrueEdu"
    if "school" in payload:
        current["school"] = str(payload["school"]).strip() or "THPT Xuân Phương"

    if isinstance(payload.get("appearance"), dict):
        app_in = payload["appearance"]
        app_cur = current.setdefault("appearance", {})
        theme = str(app_in.get("theme", app_cur.get("theme", "midnight")))
        if theme in ("midnight", "daylight", "eyecare", "contrast"):
            app_cur["theme"] = theme
        accent = str(app_in.get("accent_color", app_cur.get("accent_color", "#38bdf8")))
        if re.match(r"^#[0-9a-fA-F]{6}$", accent):
            app_cur["accent_color"] = accent
        app_cur["font_scale"] = max(85, min(135, int(app_in.get("font_scale", 100))))
        app_cur["eye_care_warmth"] = max(0, min(60, int(app_in.get("eye_care_warmth", 10))))
        app_cur["reduced_motion"] = bool(app_in.get("reduced_motion", False))

    if isinstance(payload.get("study"), dict):
        st_in = payload["study"]
        st_cur = current.setdefault("study", {})
        st_cur["default_subject"] = str(st_in.get("default_subject", "Toán 12")).strip() or "Toán 12"
        st_cur["pomodoro_study_min"] = max(1, min(480, int(st_in.get("pomodoro_study_min", 45))))
        st_cur["pomodoro_break_min"] = max(1, min(60, int(st_in.get("pomodoro_break_min", 10))))
        st_cur["auto_focus_on_login"] = bool(st_in.get("auto_focus_on_login", False))
        if st_in.get("active_policy_preset") in POLICY_PRESETS:
            st_cur["active_policy_preset"] = st_in["active_policy_preset"]

    if isinstance(payload.get("browser"), dict):
        br_in = payload["browser"]
        br_cur = current.setdefault("browser", {})
        if "homepage" in br_in:
            br_cur["homepage"] = str(br_in["homepage"]).strip() or "http://127.0.0.1:8765/"
        if "update_feed_url" in br_in:
            br_cur["update_feed_url"] = str(br_in["update_feed_url"]).strip()
        if isinstance(br_in.get("quick_links"), list):
            clean_links = []
            for lk in br_in["quick_links"][:16]:
                if isinstance(lk, dict) and lk.get("title") and lk.get("url"):
                    clean_links.append(
                        {
                            "title": str(lk["title"]).strip(),
                            "url": str(lk["url"]).strip(),
                            "category": str(lk.get("category", "Học tập")).strip(),
                        }
                    )
            br_cur["quick_links"] = clean_links

    if isinstance(payload.get("wine"), dict):
        wn_in = payload["wine"]
        wn_cur = current.setdefault("wine", {})
        wv = str(wn_in.get("windows_version", "win10")).lower()
        if wv in ("win10", "win11", "win7"):
            wn_cur["windows_version"] = wv
        wn_cur["dpi"] = max(72, min(192, int(wn_in.get("dpi", 96))))
        wn_cur["locale"] = str(wn_in.get("locale", "vi_VN.UTF-8")).strip() or "vi_VN.UTF-8"
        wn_cur["auto_create_desktop"] = bool(wn_in.get("auto_create_desktop", True))
        wn_cur["isolate_prefix_per_app"] = bool(wn_in.get("isolate_prefix_per_app", True))

    paths.profile_path.parent.mkdir(parents=True, exist_ok=True)
    paths.profile_path.write_text(
        json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    apply_status = "Saved locally"
    if os.name == "posix" and paths.apply_script.exists():
        proc = subprocess.run(
            ["sh", str(paths.apply_script), str(paths.profile_path)],
            shell=False,
            capture_output=True,
            text=True,
            check=False,
        )
        apply_status = proc.stdout.strip() or f"apply exit {proc.returncode}"

    return {"ok": True, "profile": current, "apply_status": apply_status}


class FallbackAssistant:
    """Rule-based Vietnamese intent router used if NumPy/SciPy are unavailable."""

    def predict(self, query: str) -> tuple[str, float]:
        q = query.lower()
        if ".exe" in q or "chay file" in q or "chạy file" in q or "mở phần mềm" in q:
            return "run_exe_app", 0.88
        if any(k in q for k in ("tắt", "dừng", "kết thúc", "tat ", "dung ", "ket thuc")):
            return "stop_focus", 0.86
        if any(k in q for k in ("còn bao nhiêu", "trạng thái", "tiến độ", "log", "trang thai")):
            return "check_focus_status", 0.85
        if any(k in q for k in ("có bị chặn", "kiểm tra xem", "tiktok", "facebook", "steam", "olm.vn")):
            return "check_distraction", 0.90
        if any(k in q for k in ("tập trung", "bật chế độ", "bắt đầu", "phút", "tap trung")):
            return "start_focus", 0.89
        return "open_study_help", 0.78


def build_assistant(paths: HubPaths) -> tuple[Any, Any]:
    if str(DEMO_SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(DEMO_SCRIPTS_DIR))
    try:
        from trueedu_assistant import (  # type: ignore
            TrueEduIntentClassifier,
            dispatch_intent,
        )

        dataset_path = paths.repo_root / "ai-kaggle" / "data" / "trueedu_vn_dataset.json"
        clf = TrueEduIntentClassifier(dataset_path=dataset_path)
        return clf, dispatch_intent
    except Exception:
        clf = FallbackAssistant()

        def fallback_dispatch(
            intent: str,
            conf: float,
            query: str,
            runtime_dir: Path = paths.runtime_dir,
            policy_path: Path = paths.policy_path,
        ) -> dict[str, Any]:
            focus_bin = str(find_rust_binary("trueedu-focus-guard", paths.repo_root))
            runner_bin = str(find_rust_binary("trueedu-exe-runner", paths.repo_root))
            if intent == "start_focus":
                cmd = [
                    focus_bin, "start", "--subject", "Toán 12", "--minutes", "45",
                    "--state-dir", str(runtime_dir / "focus_state"), "--dry-run", "--json",
                ]
            elif intent == "stop_focus":
                cmd = [
                    focus_bin, "stop", "--state-dir", str(runtime_dir / "focus_state"),
                    "--dry-run", "--json",
                ]
            elif intent == "check_focus_status":
                cmd = [focus_bin, "status", "--state-dir", str(runtime_dir / "focus_state"), "--json"]
            elif intent == "check_distraction":
                cmd = [
                    focus_bin, "check-target", "tiktok.com", "--config", str(policy_path),
                    "--state-dir", str(runtime_dir / "focus_state"), "--dry-run", "--json",
                ]
            elif intent == "run_exe_app":
                cmd = [
                    runner_bin, str(paths.sample_exe), "--dry-run",
                    "--prefix-root", str(runtime_dir / "prefixes"),
                    "--desktop-dir", str(runtime_dir / "applications"), "--json",
                ]
            else:
                return {
                    "query": query,
                    "predicted_intent": intent,
                    "confidence": conf,
                    "command": None,
                    "exit_code": 0,
                    "result": {"assistant_reply": "TrueEdu AI sẵn sàng hỗ trợ học tập!"},
                }
            code, res = run_rust_json(cmd)
            return {
                "query": query,
                "predicted_intent": intent,
                "confidence": conf,
                "command": cmd,
                "exit_code": code,
                "result": res,
            }

        return clf, fallback_dispatch


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>TrueEdu Hub — Cổng Học Tập, Cập Nhật & Tùy Biến Sâu</title>
  <style>
    :root {
      --bg: #090f1d;
      --bg2: #111a2e;
      --card: #131d33;
      --border: #22304d;
      --text: #f8fafc;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --green: #34d399;
      --red: #f87171;
      --amber: #fbbf24;
      --font-scale: 100%;
    }
    html { font-size: var(--font-scale); }
    body[data-theme="daylight"] {
      --bg: #f1f5f9; --bg2: #e2e8f0; --card: #ffffff;
      --border: #cbd5e1; --text: #0f172a; --muted: #475569;
    }
    body[data-theme="eyecare"] {
      --bg: #1e1912; --bg2: #282117; --card: #2c2419;
      --border: #4a3c28; --text: #fef3c7; --muted: #d6bfa0;
    }
    body[data-theme="contrast"] {
      --bg: #000000; --bg2: #0a0a0a; --card: #111111;
      --border: #ffffff; --text: #ffffff; --muted: #e2e8f0;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0; font-family: 'Segoe UI', 'Noto Sans', system-ui, sans-serif;
      background: linear-gradient(155deg, var(--bg2), var(--bg));
      color: var(--text); min-height: 100vh;
    }
    #warmOverlay {
      position: fixed; inset: 0; pointer-events: none; z-index: 9999;
      background: rgba(255, 162, 48, 0.04);
    }
    .shell { max-width: 1240px; margin: 0 auto; padding: 20px; }
    header {
      display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center;
      gap: 14px; padding-bottom: 16px; border-bottom: 1px solid var(--border);
    }
    .brand h1 { margin: 0; font-size: 1.7rem; color: var(--accent); letter-spacing: -0.02em; }
    .brand p { margin: 4px 0 0; color: var(--muted); font-size: 0.9rem; }
    .pill-row { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
    .pill {
      padding: 6px 12px; border-radius: 999px; font-size: 0.82rem; font-weight: 600;
      border: 1px solid var(--border); background: var(--card); color: var(--text);
    }
    .nav {
      display: flex; flex-wrap: wrap; gap: 8px; margin: 18px 0;
    }
    .nav button {
      background: var(--card); color: var(--muted); border: 1px solid var(--border);
      padding: 10px 16px; border-radius: 10px; cursor: pointer; font-weight: 600;
      transition: all 0.15s;
    }
    .nav button.active {
      background: var(--accent); color: #062238; border-color: var(--accent);
    }
    .tab-pane { display: none; }
    .tab-pane.active { display: block; }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(330px, 1fr)); gap: 16px; }
    .card {
      background: var(--card); border: 1px solid var(--border); border-radius: 14px;
      padding: 18px; box-shadow: 0 8px 24px rgba(0,0,0,0.18);
    }
    .card h2 { margin: 0 0 10px; font-size: 1.08rem; color: var(--accent); }
    .card h3 { margin: 14px 0 6px; font-size: 0.96rem; }
    label { display: block; font-size: 0.84rem; color: var(--muted); margin: 10px 0 4px; }
    input, select, textarea {
      width: 100%; padding: 9px 11px; border-radius: 8px; border: 1px solid var(--border);
      background: var(--bg); color: var(--text); font-size: 0.92rem; font-family: inherit;
    }
    textarea { min-height: 78px; font-family: monospace; font-size: 0.84rem; }
    .row { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; margin-top: 10px; }
    .btn {
      padding: 9px 14px; border: none; border-radius: 8px; cursor: pointer;
      font-weight: 600; font-size: 0.88rem; background: var(--accent); color: #062238;
    }
    .btn-green { background: var(--green); color: #052e16; }
    .btn-red { background: var(--red); color: #450a0a; }
    .btn-amber { background: var(--amber); color: #451a03; }
    .btn-ghost { background: transparent; color: var(--text); border: 1px solid var(--border); }
    pre {
      background: var(--bg); border: 1px solid var(--border); border-radius: 8px;
      padding: 10px; font-size: 0.8rem; color: var(--text); overflow-x: auto; max-height: 210px;
    }
    .links-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(175px, 1fr)); gap: 10px; margin-top: 10px; }
    .qlink {
      display: block; text-decoration: none; color: var(--text); background: var(--bg);
      border: 1px solid var(--border); border-radius: 10px; padding: 12px;
    }
    .qlink:hover { border-color: var(--accent); }
    .qlink small { display: block; color: var(--accent); margin-bottom: 3px; font-weight: 600; }
    .app-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(290px, 1fr)); gap: 14px; margin-top: 14px; }
    .app-card {
      background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 15px;
      display: flex; flex-direction: column; justify-content: space-between; gap: 10px;
    }
    .badge {
      display: inline-block; padding: 3px 9px; border-radius: 999px; font-size: 0.75rem; font-weight: 700;
    }
    .b-update { background: #f59e0b33; color: var(--amber); border: 1px solid #f59e0b66; }
    .b-ok { background: #10b98133; color: var(--green); border: 1px solid #10b98166; }
    .b-new { background: #38bdf822; color: var(--accent); border: 1px solid #38bdf855; }
    table { width: 100%; border-collapse: collapse; font-size: 0.85rem; margin-top: 8px; }
    th, td { border-bottom: 1px solid var(--border); padding: 7px 6px; text-align: left; }
    th { color: var(--muted); }
    .charts { display: flex; flex-wrap: wrap; gap: 12px; margin-top: 12px; }
    .charts img { max-width: 100%; max-height: 320px; border-radius: 10px; border: 1px solid var(--border); }
  </style>
</head>
<body data-theme="midnight">
  <div id="warmOverlay"></div>
  <div class="shell">
    <header>
      <div class="brand">
        <h1>TrueEdu Hub</h1>
        <p id="welcomeSub">Cổng mặc định TrueEdu OS — Cập nhật phần mềm học tập & Tùy biến sâu (THPT Xuân Phương)</p>
      </div>
      <div class="pill-row">
        <span class="pill" id="focusPill">Focus: Đang tải...</span>
        <span class="pill" id="updatesPill">Cập nhật: ...</span>
        <span class="pill" id="modePill">Mode: Safe</span>
      </div>
    </header>

    <div class="nav">
      <button class="active" onclick="switchTab('home', this)">1. Trang Chủ & Focus Guard</button>
      <button onclick="switchTab('apps', this)">2. Kho Phần Mềm & Cập Nhật</button>
      <button onclick="switchTab('customize', this)">3. Studio Tùy Biến Sâu</button>
      <button onclick="switchTab('sandbox', this)">4. Trợ Lý AI & .exe Sandbox</button>
      <button onclick="switchTab('bench', this)">5. Benchmark AI</button>
    </div>

    <!-- TAB 1: HOME & FOCUS -->
    <section id="tab-home" class="tab-pane active">
      <div class="card" style="margin-bottom:16px">
        <h2>Lối Tắt Học Tập Nhanh (Trang Mặc Định Trình Duyệt)</h2>
        <div id="quickLinksGrid" class="links-grid"></div>
      </div>

      <div class="grid">
        <div class="card">
          <h2>Điều Khiển Phiên Học Tập (Focus Guard)</h2>
          <label>Môn học</label>
          <input id="fgSubject" value="Toán 12" />
          <label>Thời lượng (phút)</label>
          <input id="fgMinutes" type="number" value="45" min="1" max="480" />
          <div class="row">
            <button class="btn btn-green" onclick="startFocus()">Bắt đầu phiên học</button>
            <button class="btn btn-red" onclick="stopFocus()">Dừng phiên</button>
            <button class="btn btn-ghost" onclick="bootstrap()">Làm mới</button>
          </div>
          <label>Kiểm tra nhanh tên miền / tiến trình</label>
          <div class="row">
            <input id="fgTarget" value="tiktok.com" style="flex:1" />
            <button class="btn btn-amber" onclick="checkTarget()">Kiểm tra</button>
          </div>
          <pre id="fgOut"></pre>
        </div>

        <div class="card">
          <h2>Nhật Ký Chống Xao Nhãng (JSONL Timestamp)</h2>
          <pre id="logsOut" style="max-height:330px"></pre>
        </div>
      </div>
    </section>

    <!-- TAB 2: SOFTWARE UPDATER -->
    <section id="tab-apps" class="tab-pane">
      <div class="card">
        <div class="row" style="justify-content:space-between; margin-top:0">
          <div>
            <h2 style="margin:0">Kho Phần Mềm Học Tập & Trình Cập Nhật TrueEdu</h2>
            <div id="feedStatus" style="color:var(--muted); font-size:0.86rem; margin-top:4px;"></div>
          </div>
          <button class="btn" onclick="checkUpdates()">Kiểm tra cập nhật ngay</button>
        </div>
        <div class="row">
          <input id="appSearch" placeholder="Tìm GeoGebra, Casio, Python, Anki..." oninput="renderApps()" style="flex:1; min-width:200px" />
          <select id="appCategory" onchange="renderApps()" style="width:auto; min-width:190px">
            <option value="">Tất cả chuyên mục</option>
          </select>
        </div>
        <div id="appsGrid" class="app-grid"></div>
      </div>

      <div class="grid" style="margin-top:16px">
        <div class="card">
          <h2>Thêm Phần Mềm / Công Cụ Học Tập Mới (Zero-Terminal)</h2>
          <label>Tên hiển thị</label>
          <input id="newAppName" placeholder="Ví dụ: Bộ đề Vật lý 12" />
          <label>Loại cài đặt</label>
          <select id="newAppType">
            <option value="wine_exe">Windows .exe (Sandbox TrueEdu)</option>
            <option value="apt">Linux Debian Package (apt)</option>
            <option value="web">Ứng dụng Web (Shortcut)</option>
          </select>
          <label>Tên gói APT / File .exe / URL</label>
          <input id="newAppPkg" placeholder="VatLy12_DeThi.exe hoặc maxima" />
          <label>Chuyên mục & Phiên bản</label>
          <div class="row" style="margin-top:0">
            <input id="newAppCat" value="Vật lý & Hóa học" style="flex:1" />
            <input id="newAppVer" value="1.0.0" style="width:110px" />
          </div>
          <label>Mô tả ngắn</label>
          <input id="newAppDesc" value="Phần mềm học tập bổ sung cho học sinh." />
          <div class="row">
            <button class="btn btn-green" onclick="addCustomApp()">+ Thêm vào kho TrueEdu</button>
          </div>
        </div>
        <div class="card">
          <h2>Lịch Sử Cài Đặt & Cập Nhật</h2>
          <pre id="appHistoryOut" style="max-height:310px"></pre>
        </div>
      </div>
    </section>

    <!-- TAB 3: DEEP CUSTOMIZATION STUDIO -->
    <section id="tab-customize" class="tab-pane">
      <div class="grid">
        <div class="card">
          <h2>Giao Diện, Bảo Vệ Mắt & Hồ Sơ Học Sinh</h2>
          <label>Tên học sinh / Lớp</label>
          <input id="custStudent" />
          <label>Trường học</label>
          <input id="custSchool" />
          <label>Chủ đề giao diện (Áp dụng tức thì)</label>
          <select id="custTheme" onchange="previewAppearance()">
            <option value="midnight">Midnight Dark (Tối hiện đại)</option>
            <option value="daylight">Daylight Paper (Sáng ban ngày)</option>
            <option value="eyecare">Eye-Care Sepia (Chống mỏi mắt)</option>
            <option value="contrast">High Contrast (Tương phản cao)</option>
          </select>
          <div class="row">
            <div style="flex:1">
              <label>Màu nhấn (Accent)</label>
              <input id="custAccent" type="color" value="#38bdf8" oninput="previewAppearance()" style="height:40px;padding:3px" />
            </div>
            <div style="flex:1">
              <label>Cỡ chữ (<span id="fontScaleVal">100</span>%)</label>
              <input id="custFontScale" type="range" min="85" max="130" value="100" oninput="previewAppearance()" />
            </div>
          </div>
          <label>Bộ lọc ánh sáng xanh ban đêm (<span id="warmVal">10</span>%)</label>
          <input id="custWarmth" type="range" min="0" max="55" value="10" oninput="previewAppearance()" />
          <label>Môn mặc định & Pomodoro (phút học / nghỉ)</label>
          <div class="row" style="margin-top:0">
            <input id="custSubject" style="flex:2" />
            <input id="custPomoStudy" type="number" style="width:85px" />
            <input id="custPomoBreak" type="number" style="width:85px" />
          </div>
          <label>URL Feed cập nhật từ xa (JSON, tùy chọn)</label>
          <input id="custFeedUrl" placeholder="https://school.edu.vn/trueedu/catalog.json" />
        </div>

        <div class="card">
          <h2>Tùy Biến Sâu Wine (.exe) & Trình Duyệt</h2>
          <label>Phiên bản Windows mô phỏng cho file .exe</label>
          <select id="custWinVer">
            <option value="win10">Windows 10 (Khuyên dùng)</option>
            <option value="win11">Windows 11</option>
            <option value="win7">Windows 7 (Phần mềm cũ)</option>
          </select>
          <label>Wine DPI (Độ phân giải chữ app Windows)</label>
          <select id="custWineDpi">
            <option value="96">96 DPI (Chuẩn 100%)</option>
            <option value="120">120 DPI (Rõ nét 125%)</option>
            <option value="144">144 DPI (Màn hình HiDPI 150%)</option>
          </select>
          <label>Locale Tiếng Việt</label>
          <input id="custLocale" value="vi_VN.UTF-8" />
          <label style="display:flex;align-items:center;gap:8px;margin-top:12px">
            <input id="custAutoDesktop" type="checkbox" style="width:auto" /> Tự động tạo shortcut .desktop một chạm
          </label>
          <label>Lối tắt nhanh trên trang chủ (JSON)</label>
          <textarea id="custQuickLinks"></textarea>
          <div class="row">
            <button class="btn btn-green" onclick="saveProfile()">Lưu & Áp Dụng Toàn Bộ Cấu Hình</button>
            <button class="btn btn-ghost" onclick="exportProfile()">Xuất Profile JSON</button>
          </div>
          <pre id="custOut" style="margin-top:10px">Sẵn sàng tùy biến...</pre>
        </div>
      </div>

      <div class="card" style="margin-top:16px">
        <div class="row" style="justify-content:space-between; margin-top:0">
          <h2 style="margin:0">Chỉnh Sửa Luật Chống Xao Nhãng (config/focus_policy.toml)</h2>
          <div class="row" style="margin-top:0">
            <button class="btn btn-ghost" onclick="applyPreset('strict_thpt')">Preset: Thi Cử Nghiêm Ngặt</button>
            <button class="btn btn-ghost" onclick="applyPreset('balanced')">Preset: Cân Bằng</button>
            <button class="btn btn-ghost" onclick="applyPreset('stem_dev')">Preset: STEM & Lập Trình</button>
          </div>
        </div>
        <div class="grid" style="margin-top:8px">
          <div>
            <label>Tên Policy & Chế độ Strict</label>
            <input id="polName" />
            <label style="display:flex;align-items:center;gap:8px;margin-top:8px">
              <input id="polStrict" type="checkbox" style="width:auto" /> Strict Mode (Cảnh báo mọi trang ngoài Whitelist)
            </label>
            <label>Whitelist Tên Miền (mỗi dòng 1 mục)</label>
            <textarea id="polWhiteDom"></textarea>
            <label>Whitelist Tiến Trình</label>
            <textarea id="polWhiteProc"></textarea>
          </div>
          <div>
            <label>Blacklist Tên Miền (mỗi dòng 1 mục)</label>
            <textarea id="polBlackDom"></textarea>
            <label>Blacklist Tiến Trình</label>
            <textarea id="polBlackProc"></textarea>
            <div class="row">
              <button class="btn" onclick="savePolicy()">Lưu Focus Policy TOML</button>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- TAB 4: AI ASSISTANT & EXE SANDBOX -->
    <section id="tab-sandbox" class="tab-pane">
      <div class="grid">
        <div class="card">
          <h2>Trợ Lý AI Điều Phối Tiếng Việt</h2>
          <label>Nhập lệnh tự nhiên</label>
          <input id="aiQuery" value="Bật chế độ tập trung học Vật lý 30 phút" />
          <div class="row">
            <button class="btn" onclick="askAi()">Phân Loại & Thực Thi An Toàn</button>
          </div>
          <pre id="aiOut">Sẵn sàng nhận lệnh...</pre>
        </div>
        <div class="card">
          <h2>Chạy File .exe Zero-Terminal (trueedu-exe-runner)</h2>
          <label>Đường dẫn / tên file .exe</label>
          <input id="exeInput" value="GeoGebra_VN_Setup.exe" />
          <div class="row">
            <button class="btn btn-green" onclick="runExe(false)">Chạy Sandbox & Sinh .desktop</button>
            <button class="btn btn-red" onclick="runExe(true)">Kiểm Tra Chặn Path Traversal</button>
          </div>
          <pre id="runnerOut">Nhấn nút để kiểm tra sandbox Wine prefix...</pre>
        </div>
      </div>
    </section>

    <!-- TAB 5: BENCHMARK -->
    <section id="tab-bench" class="tab-pane">
      <div class="card">
        <h2>Số Liệu Benchmark AI (Edge CPU & Kaggle GPU)</h2>
        <div id="benchMeta" style="color:var(--muted); font-size:0.9rem"></div>
        <div id="benchTables"></div>
        <div id="benchCharts" class="charts"></div>
      </div>
    </section>
  </div>

  <script>
    let STATE = null;

    function switchTab(id, btn) {
      document.querySelectorAll('.tab-pane').forEach(p => p.classList.remove('active'));
      document.querySelectorAll('.nav button').forEach(b => b.classList.remove('active'));
      document.getElementById('tab-' + id).classList.add('active');
      if (btn) btn.classList.add('active');
    }

    async function api(url, method = 'GET', body = null) {
      const opts = { method, headers: {} };
      if (body !== null) {
        opts.headers['Content-Type'] = 'application/json';
        opts.body = JSON.stringify(body);
      }
      const res = await fetch(url, opts);
      return await res.json();
    }

    function applyAppearanceValues(app) {
      if (!app) return;
      document.body.setAttribute('data-theme', app.theme || 'midnight');
      document.documentElement.style.setProperty('--accent', app.accent_color || '#38bdf8');
      document.documentElement.style.setProperty('--font-scale', (app.font_scale || 100) + '%');
      const alpha = ((app.eye_care_warmth || 0) * 0.0038).toFixed(3);
      document.getElementById('warmOverlay').style.background = `rgba(255, 162, 48, ${alpha})`;
    }

    function previewAppearance() {
      const fs = document.getElementById('custFontScale').value;
      const wm = document.getElementById('custWarmth').value;
      document.getElementById('fontScaleVal').textContent = fs;
      document.getElementById('warmVal').textContent = wm;
      applyAppearanceValues({
        theme: document.getElementById('custTheme').value,
        accent_color: document.getElementById('custAccent').value,
        font_scale: Number(fs),
        eye_care_warmth: Number(wm)
      });
    }

    async function bootstrap() {
      STATE = await api('/api/bootstrap');
      const p = STATE.profile || {};
      document.getElementById('welcomeSub').textContent =
        `Xin chào ${p.student_name || 'Học sinh'} (${p.school || 'THPT Xuân Phương'}) — TrueEdu OS Default Portal`;
      document.getElementById('modePill').textContent =
        STATE.live_mode ? 'Mode: TrueEdu Live OS' : 'Mode: Sandbox Safe';

      applyAppearanceValues(p.appearance);
      fillProfileForm(p);
      fillPolicyForm(STATE.policy);
      renderQuickLinks(p.browser?.quick_links || []);
      renderFocus(STATE.focus_status, STATE.logs);
      populateCategories();
      renderApps();
      renderBenchmark(STATE.benchmark);
    }

    function renderFocus(status, logs) {
      const pill = document.getElementById('focusPill');
      if (status && status.active) {
        pill.textContent = `Focus ON: ${status.subject} (${status.remaining_formatted})`;
      } else {
        pill.textContent = 'Focus: Đang nghỉ';
      }
      document.getElementById('fgOut').textContent = JSON.stringify(status, null, 2);
      if (logs) {
        document.getElementById('logsOut').textContent = JSON.stringify(logs, null, 2);
      }
    }

    function renderQuickLinks(links) {
      const el = document.getElementById('quickLinksGrid');
      el.innerHTML = '';
      for (const lk of links) {
        const a = document.createElement('a');
        a.className = 'qlink';
        a.href = lk.url;
        a.target = '_blank';
        a.innerHTML = `<small>${lk.category || 'Học tập'}</small><strong>${lk.title}</strong>`;
        el.appendChild(a);
      }
    }

    function populateCategories() {
      const sel = document.getElementById('appCategory');
      const cur = sel.value;
      const cats = [...new Set((STATE.catalog?.apps || []).map(a => a.category))];
      sel.innerHTML = '<option value="">Tất cả chuyên mục</option>';
      for (const c of cats) {
        const o = document.createElement('option');
        o.value = c; o.textContent = c;
        sel.appendChild(o);
      }
      sel.value = cur;
    }

    function renderApps() {
      const cat = STATE.catalog || {};
      const apps = cat.apps || [];
      document.getElementById('updatesPill').textContent = `Cập nhật: ${cat.updates_available || 0} gói`;
      document.getElementById('feedStatus').textContent =
        cat.feed_status || `Phiên bản danh mục ${cat.catalog_version || ''} — ${apps.length} phần mềm học tập`;
      document.getElementById('appHistoryOut').textContent = JSON.stringify(cat.history || [], null, 2);

      const q = (document.getElementById('appSearch').value || '').toLowerCase();
      const catFilter = document.getElementById('appCategory').value;
      const grid = document.getElementById('appsGrid');
      grid.innerHTML = '';

      for (const app of apps) {
        if (catFilter && app.category !== catFilter) continue;
        if (q && !(app.name + ' ' + app.description + ' ' + app.package_or_exe).toLowerCase().includes(q)) continue;

        let badgeHtml = '<span class="badge b-new">Chưa cài</span>';
        let btnText = 'Cài đặt 1 chạm';
        if (app.status === 'update_available') {
          badgeHtml = `<span class="badge b-update">Cập nhật: ${app.installed_version} → ${app.latest_version}</span>`;
          btnText = 'Cập nhật ngay';
        } else if (app.status === 'installed') {
          badgeHtml = `<span class="badge b-ok">Đã mới nhất (${app.installed_version})</span>`;
          btnText = 'Cài lại / Kiểm tra';
        }

        const card = document.createElement('div');
        card.className = 'app-card';
        card.innerHTML = `
          <div>
            <div style="display:flex;justify-content:space-between;align-items:center;gap:6px">
              <strong style="font-size:1rem">${app.name}</strong>
              ${badgeHtml}
            </div>
            <div style="color:var(--muted);font-size:0.8rem;margin:4px 0">${app.category} • ${app.install_type} • ${app.size_mb} MB</div>
            <div style="font-size:0.86rem;line-height:1.4;margin-top:6px">${app.description}</div>
          </div>
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px">
            <code style="font-size:0.78rem;color:var(--muted)">${app.package_or_exe}</code>
            <button class="btn" onclick="installApp('${app.id}')">${btnText}</button>
          </div>`;
        grid.appendChild(card);
      }
    }

    async function checkUpdates() {
      const out = await api('/api/apps/check-updates', 'POST', {});
      STATE.catalog = out;
      renderApps();
    }

    async function installApp(appId) {
      const out = await api('/api/apps/install', 'POST', { id: appId });
      if (out.catalog) STATE.catalog = out.catalog;
      renderApps();
      alert(`Hoàn tất ${appId} (v${out.installed_version || '?'})`);
    }

    async function addCustomApp() {
      const out = await api('/api/apps/add', 'POST', {
        name: document.getElementById('newAppName').value,
        install_type: document.getElementById('newAppType').value,
        package_or_exe: document.getElementById('newAppPkg').value,
        category: document.getElementById('newAppCat').value,
        latest_version: document.getElementById('newAppVer').value,
        description: document.getElementById('newAppDesc').value
      });
      if (out.catalog) {
        STATE.catalog = out.catalog;
        populateCategories();
        renderApps();
      }
    }

    function fillProfileForm(p) {
      document.getElementById('custStudent').value = p.student_name || '';
      document.getElementById('custSchool').value = p.school || '';
      document.getElementById('custTheme').value = p.appearance?.theme || 'midnight';
      document.getElementById('custAccent').value = p.appearance?.accent_color || '#38bdf8';
      document.getElementById('custFontScale').value = p.appearance?.font_scale || 100;
      document.getElementById('fontScaleVal').textContent = p.appearance?.font_scale || 100;
      document.getElementById('custWarmth').value = p.appearance?.eye_care_warmth || 10;
      document.getElementById('warmVal').textContent = p.appearance?.eye_care_warmth || 10;
      document.getElementById('custSubject').value = p.study?.default_subject || 'Toán 12';
      document.getElementById('custPomoStudy').value = p.study?.pomodoro_study_min || 45;
      document.getElementById('custPomoBreak').value = p.study?.pomodoro_break_min || 10;
      document.getElementById('custFeedUrl').value = p.browser?.update_feed_url || '';
      document.getElementById('custWinVer').value = p.wine?.windows_version || 'win10';
      document.getElementById('custWineDpi').value = String(p.wine?.dpi || 96);
      document.getElementById('custLocale').value = p.wine?.locale || 'vi_VN.UTF-8';
      document.getElementById('custAutoDesktop').checked = Boolean(p.wine?.auto_create_desktop);
      document.getElementById('custQuickLinks').value = JSON.stringify(p.browser?.quick_links || [], null, 2);
      document.getElementById('fgSubject').value = p.study?.default_subject || 'Toán 12';
      document.getElementById('fgMinutes').value = p.study?.pomodoro_study_min || 45;
    }

    async function saveProfile() {
      let links = [];
      try { links = JSON.parse(document.getElementById('custQuickLinks').value || '[]'); } catch (e) {}
      const payload = {
        student_name: document.getElementById('custStudent').value,
        school: document.getElementById('custSchool').value,
        appearance: {
          theme: document.getElementById('custTheme').value,
          accent_color: document.getElementById('custAccent').value,
          font_scale: Number(document.getElementById('custFontScale').value),
          eye_care_warmth: Number(document.getElementById('custWarmth').value),
          reduced_motion: false
        },
        study: {
          default_subject: document.getElementById('custSubject').value,
          pomodoro_study_min: Number(document.getElementById('custPomoStudy').value),
          pomodoro_break_min: Number(document.getElementById('custPomoBreak').value)
        },
        browser: {
          homepage: 'http://127.0.0.1:8765/',
          update_feed_url: document.getElementById('custFeedUrl').value,
          quick_links: links
        },
        wine: {
          windows_version: document.getElementById('custWinVer').value,
          dpi: Number(document.getElementById('custWineDpi').value),
          locale: document.getElementById('custLocale').value,
          auto_create_desktop: document.getElementById('custAutoDesktop').checked,
          isolate_prefix_per_app: true
        }
      };
      const out = await api('/api/profile/save', 'POST', payload);
      document.getElementById('custOut').textContent = JSON.stringify(out, null, 2);
      await bootstrap();
    }

    function exportProfile() {
      const blob = new Blob([JSON.stringify(STATE.profile, null, 2)], { type: 'application/json' });
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = 'trueedu_profile_backup.json';
      a.click();
    }

    function fillPolicyForm(pol) {
      if (!pol) return;
      document.getElementById('polName').value = pol.policy_name || '';
      document.getElementById('polStrict').checked = Boolean(pol.strict_mode);
      document.getElementById('polWhiteDom').value = (pol.whitelist_domains || []).join('\n');
      document.getElementById('polWhiteProc').value = (pol.whitelist_processes || []).join('\n');
      document.getElementById('polBlackDom').value = (pol.blacklist_domains || []).join('\n');
      document.getElementById('polBlackProc').value = (pol.blacklist_processes || []).join('\n');
    }

    async function savePolicy() {
      const splitLines = id => document.getElementById(id).value.split(/\r?\n/).map(s => s.trim()).filter(Boolean);
      const out = await api('/api/policy/save', 'POST', {
        policy_name: document.getElementById('polName').value,
        strict_mode: document.getElementById('polStrict').checked,
        whitelist_domains: splitLines('polWhiteDom'),
        whitelist_processes: splitLines('polWhiteProc'),
        blacklist_domains: splitLines('polBlackDom'),
        blacklist_processes: splitLines('polBlackProc')
      });
      STATE.policy = out.policy;
      document.getElementById('custOut').textContent = JSON.stringify(out, null, 2);
    }

    async function applyPreset(preset) {
      const out = await api('/api/policy/preset', 'POST', { preset });
      STATE.policy = out.policy;
      fillPolicyForm(out.policy);
      document.getElementById('custOut').textContent = `Đã áp dụng preset '${preset}' vào focus_policy.toml`;
    }

    async function startFocus() {
      const out = await api('/api/focus/start', 'POST', {
        subject: document.getElementById('fgSubject').value,
        minutes: Number(document.getElementById('fgMinutes').value)
      });
      await bootstrap();
      document.getElementById('fgOut').textContent = JSON.stringify(out, null, 2);
    }
    async function stopFocus() {
      const out = await api('/api/focus/stop', 'POST', {});
      await bootstrap();
      document.getElementById('fgOut').textContent = JSON.stringify(out, null, 2);
    }
    async function checkTarget() {
      const out = await api('/api/focus/check', 'POST', {
        target: document.getElementById('fgTarget').value
      });
      await bootstrap();
      document.getElementById('fgOut').textContent = JSON.stringify(out, null, 2);
    }
    async function askAi() {
      const out = await api('/api/assistant', 'POST', {
        query: document.getElementById('aiQuery').value
      });
      document.getElementById('aiOut').textContent = JSON.stringify(out, null, 2);
      await bootstrap();
    }
    async function runExe(traversal) {
      const exe = traversal ? '../malicious.exe' : document.getElementById('exeInput').value;
      const out = await api('/api/runner/run', 'POST', { exe });
      document.getElementById('runnerOut').textContent = JSON.stringify(out, null, 2);
    }

    function renderBenchmark(b) {
      if (!b || !b.tasks) return;
      document.getElementById('benchMeta').textContent =
        `Môi trường: ${b.environment?.mode || '-'} | Dữ liệu: ${b.dataset?.total_samples || 0} mẫu`;
      let html = '';
      for (const [k, title] of [
        ['intent_classification', 'Task 1: Phân loại ý định điều khiển (6 lớp)'],
        ['focus_classification', 'Task 2: Phân loại học tập vs. xao nhãng (2 lớp)']
      ]) {
        const t = b.tasks[k];
        if (!t) continue;
        html += `<h3>${title}</h3><table><tr><th>Mô hình</th><th>Tầng</th><th>Acc</th><th>Macro-F1</th><th>Latency</th><th>RAM</th><th>VRAM</th></tr>`;
        for (const m of t.models) {
          html += `<tr><td>${m.model_name}</td><td>${m.tier}</td><td>${(m.accuracy*100).toFixed(2)}%</td>` +
            `<td>${(m.macro_f1*100).toFixed(2)}%</td><td>${m.latency_mean_ms.toFixed(2)} ms</td>` +
            `<td>${m.peak_ram_mb.toFixed(2)} MB</td><td>${(m.peak_vram_mb||0).toFixed(2)} MB</td></tr>`;
        }
        html += '</table>';
      }
      document.getElementById('benchTables').innerHTML = html;
      const cdiv = document.getElementById('benchCharts');
      cdiv.innerHTML = '';
      for (const fn of (b.charts || [])) {
        const img = document.createElement('img');
        img.src = `/artifacts/${encodeURIComponent(fn)}`;
        cdiv.appendChild(img);
      }
    }

    bootstrap();
  </script>
</body>
</html>
"""


def create_handler(paths: HubPaths, classifier: Any, dispatcher: Any, live_mode: bool, allow_live_apt: bool):
    class TrueEduHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            pass

        def _send_json(self, code: int, payload: Any) -> None:
            body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            return json.loads(raw.decode("utf-8"))

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/":
                body = HTML_PAGE.encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if parsed.path == "/api/bootstrap":
                focus_bin = str(find_rust_binary("trueedu-focus-guard", paths.repo_root))
                _, focus_status = run_rust_json(
                    [focus_bin, "status", "--state-dir", str(paths.state_dir), "--json"]
                )
                _, logs = run_rust_json(
                    [focus_bin, "logs", "--state-dir", str(paths.state_dir), "--limit", "15", "--json"]
                )
                summary_path = paths.artifacts_dir / "benchmark_summary.json"
                benchmark = (
                    json.loads(summary_path.read_text(encoding="utf-8"))
                    if summary_path.exists()
                    else None
                )
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "live_mode": live_mode,
                        "profile": load_profile(paths),
                        "policy": load_policy_dict(paths.policy_path),
                        "catalog": enrich_catalog(paths),
                        "focus_status": focus_status,
                        "logs": logs if isinstance(logs, list) else [],
                        "benchmark": benchmark,
                    },
                )
                return

            if parsed.path.startswith("/artifacts/"):
                rel_name = parsed.path[len("/artifacts/") :]
                if not rel_name or Path(rel_name).name != rel_name or ".." in rel_name:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid filename"})
                    return
                candidate = (paths.artifacts_dir / rel_name).resolve()
                if not candidate.is_relative_to(paths.artifacts_dir.resolve()) or not candidate.is_file():
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "Artifact not found"})
                    return
                ext = candidate.suffix.lower()
                mime = {
                    ".png": "image/png",
                    ".svg": "image/svg+xml",
                    ".json": "application/json; charset=utf-8",
                    ".md": "text/markdown; charset=utf-8",
                }.get(ext, "application/octet-stream")
                data = candidate.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", mime)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            try:
                payload = self._read_json()

                if parsed.path == "/api/focus/start":
                    focus_bin = str(find_rust_binary("trueedu-focus-guard", paths.repo_root))
                    subject = str(payload.get("subject", "Toán 12"))
                    minutes = str(int(payload.get("minutes", 45)))
                    _, data = run_rust_json(
                        [
                            focus_bin, "start", "--subject", subject, "--minutes", minutes,
                            "--state-dir", str(paths.state_dir), "--dry-run", "--json",
                        ]
                    )
                    self._send_json(HTTPStatus.OK, data)
                    return

                if parsed.path == "/api/focus/stop":
                    focus_bin = str(find_rust_binary("trueedu-focus-guard", paths.repo_root))
                    _, data = run_rust_json(
                        [focus_bin, "stop", "--state-dir", str(paths.state_dir), "--dry-run", "--json"]
                    )
                    self._send_json(HTTPStatus.OK, data)
                    return

                if parsed.path == "/api/focus/check":
                    focus_bin = str(find_rust_binary("trueedu-focus-guard", paths.repo_root))
                    target = str(payload.get("target", "tiktok.com"))
                    _, data = run_rust_json(
                        [
                            focus_bin, "check-target", target,
                            "--config", str(paths.policy_path),
                            "--state-dir", str(paths.state_dir),
                            "--dry-run", "--json",
                        ]
                    )
                    self._send_json(HTTPStatus.OK, data)
                    return

                if parsed.path == "/api/runner/run":
                    runner_bin = str(find_rust_binary("trueedu-exe-runner", paths.repo_root))
                    profile = load_profile(paths)
                    win_ver = str(profile.get("wine", {}).get("windows_version", "win10"))
                    req_exe = str(payload.get("exe", "GeoGebra_VN_Setup.exe"))
                    if ".." in req_exe or "/" in req_exe or "\\" in req_exe:
                        exe_arg = req_exe
                    else:
                        cand = paths.repo_root / "demo-kit" / "assets" / "sample_app" / req_exe
                        exe_arg = str(cand if cand.exists() else paths.sample_exe)
                    code, data = run_rust_json(
                        [
                            runner_bin, exe_arg, "--dry-run", "--win-version", win_ver,
                            "--prefix-root", str(paths.prefix_root),
                            "--desktop-dir", str(paths.desktop_dir), "--json",
                        ]
                    )
                    self._send_json(HTTPStatus.OK if code == 0 else HTTPStatus.BAD_REQUEST, data)
                    return

                if parsed.path == "/api/assistant":
                    query = str(payload.get("query", "")).strip()
                    if not query:
                        self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Empty query"})
                        return
                    intent, conf = classifier.predict(query)
                    out = dispatcher(
                        intent,
                        conf,
                        query,
                        runtime_dir=paths.runtime_dir,
                        policy_path=paths.policy_path,
                    )
                    self._send_json(HTTPStatus.OK, out)
                    return

                if parsed.path == "/api/apps/check-updates":
                    self._send_json(HTTPStatus.OK, check_updates(paths, load_profile(paths)))
                    return

                if parsed.path == "/api/apps/install":
                    app_id = str(payload.get("id", ""))
                    res = install_or_update_app(
                        paths, app_id, load_profile(paths), allow_live_apt=allow_live_apt
                    )
                    self._send_json(HTTPStatus.OK, res)
                    return

                if parsed.path == "/api/apps/add":
                    self._send_json(HTTPStatus.OK, add_custom_app(paths, payload))
                    return

                if parsed.path == "/api/policy/save":
                    saved = save_policy_toml(paths.policy_path, payload)
                    self._send_json(HTTPStatus.OK, {"ok": True, "policy": saved})
                    return

                if parsed.path == "/api/policy/preset":
                    preset = str(payload.get("preset", "balanced"))
                    if preset not in POLICY_PRESETS:
                        self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Unknown preset"})
                        return
                    saved = save_policy_toml(paths.policy_path, POLICY_PRESETS[preset])
                    self._send_json(HTTPStatus.OK, {"ok": True, "policy": saved})
                    return

                if parsed.path in ("/api/profile/save", "/api/profile/import"):
                    self._send_json(HTTPStatus.OK, save_profile(paths, payload))
                    return

                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})

    return TrueEduHandler


def run_self_check() -> int:
    real = default_paths()
    with tempfile.TemporaryDirectory() as tmp:
        tdir = Path(tmp)
        cfg_dir = tdir / "config"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        for fname in ("trueedu_profile.json", "focus_policy.toml", "study_apps_catalog.json"):
            shutil.copy2(real.repo_root / "config" / fname, cfg_dir / fname)

        runtime = tdir / "runtime"
        paths = HubPaths(
            repo_root=real.repo_root,
            profile_path=cfg_dir / "trueedu_profile.json",
            policy_path=cfg_dir / "focus_policy.toml",
            catalog_path=cfg_dir / "study_apps_catalog.json",
            installed_path=runtime / "installed_apps.json",
            runtime_dir=runtime,
            state_dir=runtime / "focus_state",
            prefix_root=runtime / "prefixes",
            desktop_dir=runtime / "applications",
            artifacts_dir=real.artifacts_dir,
            sample_exe=real.sample_exe,
            apply_script=real.apply_script,
        )
        clf, disp = build_assistant(paths)
        server = ThreadingHTTPServer(
            ("127.0.0.1", 0), create_handler(paths, clf, disp, live_mode=False, allow_live_apt=False)
        )
        port = server.server_address[1]
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            base = f"http://127.0.0.1:{port}"
            with urllib.request.urlopen(f"{base}/", timeout=5) as r:
                assert r.status == 200 and "TrueEdu Hub" in r.read().decode("utf-8")
            with urllib.request.urlopen(f"{base}/api/bootstrap", timeout=5) as r:
                boot = json.loads(r.read().decode("utf-8"))
                assert boot["catalog"]["updates_available"] >= 1

            def post(path: str, data: dict[str, Any]) -> dict[str, Any]:
                req = urllib.request.Request(
                    f"{base}{path}",
                    data=json.dumps(data).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=10) as r:
                    assert r.status == 200
                    return json.loads(r.read().decode("utf-8"))

            upd = post("/api/apps/check-updates", {})
            assert len(upd["apps"]) >= 14
            inst = post("/api/apps/install", {"id": "geogebra-vn-winexe"})
            assert inst["ok"] is True and inst["installed_version"] == "6.0.820"
            prof = post("/api/profile/save", {"appearance": {"theme": "eyecare", "font_scale": 110}})
            assert prof["profile"]["appearance"]["theme"] == "eyecare"
            pol = post("/api/policy/preset", {"preset": "stem_dev"})
            assert "github.com" in pol["policy"]["whitelist_domains"]
            ai = post("/api/assistant", {"query": "Bật chế độ tập trung học Toán 45 phút"})
            assert ai["exit_code"] == 0

            print(f"[TrueEdu Hub Check] OK (HTTP 200 tren tat ca endpoint, port={port})")
            return 0
        finally:
            server.shutdown()
            server.server_close()


def main() -> None:
    parser = argparse.ArgumentParser(description="TrueEdu Hub Web Portal")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--open", action="store_true")
    parser.add_argument("--live-mode", action="store_true")
    parser.add_argument("--allow-live-apt", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    if args.check:
        sys.exit(run_self_check())

    paths = default_paths()
    paths.runtime_dir.mkdir(parents=True, exist_ok=True)
    clf, disp = build_assistant(paths)
    server = ThreadingHTTPServer(
        (args.host, args.port),
        create_handler(paths, clf, disp, live_mode=args.live_mode, allow_live_apt=args.allow_live_apt),
    )
    url = f"http://{args.host}:{args.port}/"
    print(f"TrueEdu Hub dang chay tai: {url} (Ctrl+C de dung)")
    if args.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDa dung TrueEdu Hub.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
