use std::path::PathBuf;
use std::process::Command;
use tempfile::TempDir;
use trueedu_focus_guard::{CheckResult, FocusEvent, SessionState, SessionStatus, Verdict};

fn policy_path() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("..")
        .join("..")
        .join("config")
        .join("focus_policy.toml")
}

#[test]
fn integration_focus_guard_full_study_lifecycle() {
    let temp = TempDir::new().unwrap();
    let state_dir = temp.path().join("state");
    let cfg = policy_path();
    assert!(cfg.exists(), "focus_policy.toml must exist at {cfg:?}");

    let bin = env!("CARGO_BIN_EXE_trueedu-focus-guard");

    // 1. Start study session
    let start_out = Command::new(bin)
        .args([
            "start",
            "--subject",
            "Toán 12",
            "--minutes",
            "45",
            "--dry-run",
            "--state-dir",
        ])
        .arg(&state_dir)
        .arg("--json")
        .output()
        .unwrap();
    assert!(
        start_out.status.success(),
        "{}",
        String::from_utf8_lossy(&start_out.stderr)
    );
    let session: SessionState = serde_json::from_slice(&start_out.stdout).unwrap();
    assert!(session.active);
    assert!(session.session_id.starts_with("trueedu-"));
    assert_eq!(session.subject, "Toán 12");
    assert_eq!(session.planned_minutes, 45);

    // 2. Status check
    let status_out = Command::new(bin)
        .args(["status", "--state-dir"])
        .arg(&state_dir)
        .arg("--json")
        .output()
        .unwrap();
    assert!(status_out.status.success());
    let status: SessionStatus = serde_json::from_slice(&status_out.stdout).unwrap();
    assert!(status.active);
    assert!(status.remaining_seconds > 0);

    // 3. Blocked domain: tiktok.com
    let tiktok_out = Command::new(bin)
        .args(["check-target", "tiktok.com", "--config"])
        .arg(&cfg)
        .arg("--state-dir")
        .arg(&state_dir)
        .args(["--dry-run", "--json"])
        .output()
        .unwrap();
    assert!(tiktok_out.status.success());
    let tiktok: CheckResult = serde_json::from_slice(&tiktok_out.stdout).unwrap();
    assert_eq!(tiktok.verdict, Verdict::Block);

    // 4. Allowed study domain: olm.vn
    let olm_out = Command::new(bin)
        .args(["check-target", "olm.vn", "--config"])
        .arg(&cfg)
        .arg("--state-dir")
        .arg(&state_dir)
        .args(["--dry-run", "--json"])
        .output()
        .unwrap();
    assert!(olm_out.status.success());
    let olm: CheckResult = serde_json::from_slice(&olm_out.stdout).unwrap();
    assert_eq!(olm.verdict, Verdict::Allow);

    // 5. Blocked game process: LeagueClient.exe
    let lol_out = Command::new(bin)
        .args(["check-target", "LeagueClient.exe", "--config"])
        .arg(&cfg)
        .arg("--state-dir")
        .arg(&state_dir)
        .args(["--dry-run", "--json"])
        .output()
        .unwrap();
    assert!(lol_out.status.success());
    let lol: CheckResult = serde_json::from_slice(&lol_out.stdout).unwrap();
    assert_eq!(lol.verdict, Verdict::Block);

    // 6. Inspect logs
    let logs_out = Command::new(bin)
        .args(["logs", "--state-dir"])
        .arg(&state_dir)
        .args(["--limit", "10", "--json"])
        .output()
        .unwrap();
    assert!(logs_out.status.success());
    let events: Vec<FocusEvent> = serde_json::from_slice(&logs_out.stdout).unwrap();
    assert_eq!(events.len(), 4);

    // 7. Stop study session
    let stop_out = Command::new(bin)
        .args(["stop", "--state-dir"])
        .arg(&state_dir)
        .args(["--dry-run", "--json"])
        .output()
        .unwrap();
    assert!(stop_out.status.success());
    let stopped: SessionStatus = serde_json::from_slice(&stop_out.stdout).unwrap();
    assert!(!stopped.active);

    // 8. After stop, tiktok.com is allowed again
    let after_stop_out = Command::new(bin)
        .args(["check-target", "tiktok.com", "--config"])
        .arg(&cfg)
        .arg("--state-dir")
        .arg(&state_dir)
        .args(["--dry-run", "--json"])
        .output()
        .unwrap();
    assert!(after_stop_out.status.success());
    let after_stop: CheckResult = serde_json::from_slice(&after_stop_out.stdout).unwrap();
    assert_eq!(after_stop.verdict, Verdict::Allow);
    assert!(!after_stop.session_active);
}
