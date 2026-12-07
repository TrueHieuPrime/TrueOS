#!/usr/bin/env python3
"""TrueEdu Zero-Terminal Vietnamese AI Assistant & Safe System Action Dispatcher."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Any

import numpy as np
from scipy.special import softmax


REPO_ROOT = Path(__file__).resolve().parents[2]
AI_SCRIPTS_DIR = REPO_ROOT / "ai-kaggle" / "scripts"
DEFAULT_DATASET = REPO_ROOT / "ai-kaggle" / "data" / "trueedu_vn_dataset.json"
DEFAULT_SUMMARY = REPO_ROOT / "ai-kaggle" / "artifacts" / "benchmark_summary.json"
DEFAULT_POLICY = REPO_ROOT / "config" / "focus_policy.toml"
DEFAULT_RUNTIME = REPO_ROOT / "demo-kit" / ".demo_runtime"
DEFAULT_SAMPLE_EXE = REPO_ROOT / "demo-kit" / "assets" / "sample_app" / "GeoGebra_VN_Setup.exe"

if str(AI_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(AI_SCRIPTS_DIR))

from benchmark_model import SciPyLogisticModel  # noqa: E402


VIET_MAP = str.maketrans(
    "áàảãạăắằẳẵặâấầẩẫậéèẻẽẹêếềểễệíìỉĩịóòỏõọôốồổỗộơớờởỡợúùủũụưứừửữựýỳỷỹỵđ"
    "ÁÀẢÃẠĂẮẰẲẴẶÂẤẦẨẪẬÉÈẺẼẸÊẾỀỂỄỆÍÌỈĨỊÓÒỎÕỌÔỐỒỔỖỘƠỚỜỞỠỢÚÙỦŨỤƯỨỪỬỮỰÝỲỶỸỴĐ",
    "aaaaaaaaaaaaaaaaaeeeeeeeeeeeiiiiiooooooooooooooooouuuuuuuuuuuyyyyyd"
    "AAAAAAAAAAAAAAAAAEEEEEEEEEEEIIIIIOOOOOOOOOOOOOOOOOUUUUUUUUUUUYYYYYD",
)

SUBJECT_KEYWORDS: list[tuple[str, str]] = [
    ("toan", "Toán học"),
    ("vat ly", "Vật lý"),
    ("hoa hoc", "Hóa học"),
    ("tieng anh", "Tiếng Anh"),
    ("anh van", "Tiếng Anh"),
    ("ngu van", "Ngữ văn"),
    ("sinh hoc", "Sinh học"),
    ("lich su", "Lịch sử"),
    ("dia ly", "Địa lý"),
    ("tin hoc", "Tin học"),
    ("python", "Tin học Python"),
    ("gdcd", "Giáo dục công dân"),
    ("ly", "Vật lý"),
    ("hoa", "Hóa học"),
    ("van", "Ngữ văn"),
    ("sinh", "Sinh học"),
    ("su", "Lịch sử"),
    ("dia", "Địa lý"),
    ("tin", "Tin học"),
]

KNOWN_TARGETS = [
    "edu.youtube.com",
    "youtube.com",
    "tiktok.com",
    "facebook.com",
    "fb.com",
    "instagram.com",
    "shopee.vn",
    "netflix.com",
    "twitch.tv",
    "olm.vn",
    "hocmai.vn",
    "vio.edu.vn",
    "khanacademy.org",
    "desmos.com",
    "geogebra.org",
    "leagueclient.exe",
    "steam.exe",
    "discord.exe",
    "geogebra.exe",
    "steam",
    "discord",
    "valorant",
    "garena",
]


def strip_accents(text: str) -> str:
    return text.translate(VIET_MAP).lower()


def find_rust_binary(name: str) -> Path:
    env_key = "TRUEEDU_FOCUS_BIN" if name == "trueedu-focus-guard" else "TRUEEDU_RUNNER_BIN"
    if os.environ.get(env_key):
        cand = Path(os.environ[env_key])
        if cand.exists():
            return cand

    exe_suffix = ".exe" if os.name == "nt" else ""
    for profile in ("release", "debug"):
        cand = REPO_ROOT / "target" / profile / f"{name}{exe_suffix}"
        if cand.exists():
            return cand

    for sys_cand in (Path("/usr/local/bin") / name, Path("/usr/bin") / name):
        if sys_cand.exists():
            return sys_cand

    found = shutil.which(name) or shutil.which(f"{name}{exe_suffix}")
    if found:
        return Path(found)

    raise FileNotFoundError(
        f"Khong tim thay binary '{name}'. Hay chay 'cargo build --workspace' truoc."
    )


class TrueEduIntentClassifier:
    """Fast local Vietnamese intent classifier trained from trueedu_vn_dataset.json."""

    def __init__(self, dataset_path: Path = DEFAULT_DATASET) -> None:
        raw = json.loads(dataset_path.read_text(encoding="utf-8"))
        items = raw["intent_classification"]
        texts = [row["text"] for row in items]
        labels = [row["label"] for row in items]
        self.model = SciPyLogisticModel(reg_lambda=8e-4, max_iter=200).fit(texts, labels)

    def predict(self, query: str) -> tuple[str, float]:
        assert self.model.weights is not None and self.model.bias is not None
        x_vec = self.model.vectorizer.transform([query])
        logits = np.asarray(x_vec @ self.model.weights + self.model.bias).ravel()
        probs = softmax(logits)
        best_idx = int(np.argmax(probs))
        return self.model.classes[best_idx], float(probs[best_idx])


def extract_entities(query: str) -> dict[str, Any]:
    ascii_q = strip_accents(query)

    minutes = 45
    m_dur = re.search(r"(\d{1,3})\s*(?:phut|p\b|min)", ascii_q)
    if m_dur:
        minutes = max(1, min(480, int(m_dur.group(1))))

    subject = "Tự học tổng hợp"
    for kw, display_name in SUBJECT_KEYWORDS:
        if re.search(rf"\b{re.escape(kw)}\b", ascii_q):
            subject = display_name
            break

    target = "tiktok.com"
    m_exe = re.search(r"([\w.-]+\.exe)", query, flags=re.IGNORECASE)
    m_domain = re.search(r"([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})", query)
    if m_exe:
        target = m_exe.group(1)
    elif m_domain:
        target = m_domain.group(1).lower()
    else:
        for known in KNOWN_TARGETS:
            if known in ascii_q:
                target = known
                break

    exe_path = DEFAULT_SAMPLE_EXE
    if m_exe:
        requested = m_exe.group(1)
        sample_dir = REPO_ROOT / "demo-kit" / "assets" / "sample_app"
        candidate = sample_dir / Path(requested).name
        if candidate.exists() and candidate.is_file():
            exe_path = candidate

    return {
        "subject": subject,
        "minutes": minutes,
        "target": target,
        "exe_path": str(exe_path),
    }


def dispatch_intent(
    intent: str,
    confidence: float,
    query: str,
    runtime_dir: Path = DEFAULT_RUNTIME,
    policy_path: Path = DEFAULT_POLICY,
) -> dict[str, Any]:
    entities = extract_entities(query)
    state_dir = runtime_dir / "focus_state"
    prefix_root = runtime_dir / "prefixes"
    desktop_dir = runtime_dir / "applications"
    runtime_dir.mkdir(parents=True, exist_ok=True)

    # Strict explicit allowlist mapping — NEVER shell=True
    if intent == "start_focus":
        bin_path = find_rust_binary("trueedu-focus-guard")
        cmd = [
            str(bin_path),
            "start",
            "--subject",
            entities["subject"],
            "--minutes",
            str(entities["minutes"]),
            "--state-dir",
            str(state_dir),
            "--dry-run",
            "--json",
        ]
    elif intent == "stop_focus":
        bin_path = find_rust_binary("trueedu-focus-guard")
        cmd = [
            str(bin_path),
            "stop",
            "--state-dir",
            str(state_dir),
            "--dry-run",
            "--json",
        ]
    elif intent == "check_focus_status":
        bin_path = find_rust_binary("trueedu-focus-guard")
        cmd = [
            str(bin_path),
            "status",
            "--state-dir",
            str(state_dir),
            "--json",
        ]
    elif intent == "check_distraction":
        bin_path = find_rust_binary("trueedu-focus-guard")
        cmd = [
            str(bin_path),
            "check-target",
            entities["target"],
            "--config",
            str(policy_path),
            "--state-dir",
            str(state_dir),
            "--dry-run",
            "--json",
        ]
    elif intent == "run_exe_app":
        bin_path = find_rust_binary("trueedu-exe-runner")
        cmd = [
            str(bin_path),
            entities["exe_path"],
            "--dry-run",
            "--prefix-root",
            str(prefix_root),
            "--desktop-dir",
            str(desktop_dir),
            "--json",
        ]
    elif intent == "open_study_help":
        return {
            "query": query,
            "predicted_intent": intent,
            "confidence": round(confidence, 4),
            "entities": entities,
            "command": None,
            "exit_code": 0,
            "result": {
                "assistant_reply": (
                    "Gợi ý học tập TrueEdu: Hãy chia buổi học thành phiên 45 phút với "
                    "trueedu-focus-guard, ghi chép ý chính và ôn tập trên TrueEdu Hub."
                )
            },
        }
    else:
        raise ValueError(f"Intent khong nam trong allowlist an toan: {intent}")

    proc = subprocess.run(
        cmd,
        shell=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )

    parsed_result: Any
    try:
        parsed_result = json.loads(proc.stdout) if proc.stdout.strip() else {}
    except json.JSONDecodeError:
        parsed_result = {"raw_stdout": proc.stdout.strip()}

    return {
        "query": query,
        "predicted_intent": intent,
        "confidence": round(confidence, 4),
        "entities": entities,
        "command": cmd,
        "exit_code": proc.returncode,
        "stderr": proc.stderr.strip(),
        "result": parsed_result,
    }


def print_benchmark_summary(summary_path: Path = DEFAULT_SUMMARY) -> None:
    if not summary_path.exists():
        print(f"[TrueEdu] Chua tim thay {summary_path}. Hay chay ai-kaggle/scripts/benchmark_model.py.")
        return

    data = json.loads(summary_path.read_text(encoding="utf-8"))
    env = data.get("environment", {})
    print("\n=== SO LIEU BENCHMARK AI TU KAGGLE / EDGE (benchmark_summary.json) ===")
    print(f"Moi truong : {env.get('mode', 'Unknown')} | GPU: {env.get('gpu_name') or 'CPU'}")
    print(f"Bo du lieu : {data.get('dataset', {}).get('total_samples', 0)} mau ({data.get('dataset', {}).get('split', '')})")

    for task_key, title in [
        ("intent_classification", "Task 1: Phan loai y dinh dieu khien (6 lop)"),
        ("focus_classification", "Task 2: Phan loai hoc tap vs. xao nhang (2 lop)"),
    ]:
        task = data.get("tasks", {}).get(task_key, {})
        print(f"\n[{title}] (Best: {task.get('best_model', '-')})")
        print(f"{'Mo hinh':<48} | {'Acc':>7} | {'Macro-F1':>8} | {'Lat(ms)':>8} | {'RAM(MB)':>8} | {'VRAM(MB)':>8}")
        print("-" * 102)
        for m in task.get("models", []):
            print(
                f"{m['model_name'][:48]:<48} | "
                f"{m['accuracy']*100:>6.2f}% | "
                f"{m['macro_f1']*100:>7.2f}% | "
                f"{m['latency_mean_ms']:>8.3f} | "
                f"{m['peak_ram_mb']:>8.2f} | "
                f"{m.get('peak_vram_mb', 0.0):>8.2f}"
            )


def run_demo_sequence(runtime_dir: Path, summary_path: Path) -> int:
    clf = TrueEduIntentClassifier()
    demo_queries = [
        "Bật chế độ tập trung học Toán 45 phút",
        "Kiểm tra xem tiktok.com có bị chặn không",
        "Chạy file GeoGebra_VN_Setup.exe giúp mình",
        "Còn bao nhiêu phút nữa hết giờ học",
    ]

    print("=== TRO LY DIEU PHOI TIENG VIET TRUEEDU (ZERO-TERMINAL SAFE DISPATCH) ===")
    for idx, q in enumerate(demo_queries, start=1):
        intent, conf = clf.predict(q)
        out = dispatch_intent(intent, conf, q, runtime_dir=runtime_dir)
        print(f"\n[Lenh #{idx}] Nguoi dung: \"{q}\"")
        print(f"  -> AI du doan   : {intent} (do tin cay: {conf * 100:.1f}%)")
        if out["command"]:
            cmd_preview = " ".join(
                [Path(out["command"][0]).name] + out["command"][1:]
            )
            print(f"  -> Action an toan: {cmd_preview}")
        res = out["result"]
        if isinstance(res, dict):
            if "verdict" in res:
                print(f"  -> Ket qua       : {res['verdict']} ({res.get('action')}) - {res.get('reason')}")
            elif "app_slug" in res:
                print(f"  -> Ket qua       : Prefix={res['prefix_dir']} | Desktop={res.get('desktop_file')}")
            elif "subject" in res and "remaining_formatted" in res:
                print(f"  -> Ket qua       : Mon={res['subject']} | Con lai={res['remaining_formatted']} | Active={res['active']}")
            elif "session_id" in res:
                print(f"  -> Ket qua       : Bat dau phien {res['subject']} ({res['planned_minutes']} phut)")
        if out["exit_code"] != 0:
            print(f"  [!] Exit code {out['exit_code']}: {out.get('stderr', '')}")
            return out["exit_code"]

    print_benchmark_summary(summary_path)
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="TrueEdu Vietnamese AI Assistant")
    parser.add_argument("--query", type=str, help="Cau lenh tieng Viet don le")
    parser.add_argument("--demo", action="store_true", help="Chay kich ban demo 4 lenh + benchmark summary")
    parser.add_argument("--summary", action="store_true", help="In bang so lieu benchmark_summary.json")
    parser.add_argument("--runtime-dir", type=Path, default=DEFAULT_RUNTIME)
    parser.add_argument("--summary-path", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--json", action="store_true", help="Xuat JSON cho --query")
    args = parser.parse_args()

    if args.summary and not args.demo and not args.query:
        print_benchmark_summary(args.summary_path)
        return

    if args.demo:
        code = run_demo_sequence(args.runtime_dir, args.summary_path)
        sys.exit(code)

    if args.query:
        clf = TrueEduIntentClassifier()
        intent, conf = clf.predict(args.query)
        out = dispatch_intent(intent, conf, args.query, runtime_dir=args.runtime_dir)
        if args.json:
            print(json.dumps(out, ensure_ascii=False, indent=2))
        else:
            print(f"Query  : {args.query}")
            print(f"Intent : {intent} ({conf * 100:.1f}%)")
            print(f"Result : {json.dumps(out['result'], ensure_ascii=False, indent=2)}")
        sys.exit(out["exit_code"])

    parser.print_help()


if __name__ == "__main__":
    main()
