use focus_guard::{CheckResult, FocusEvent, SessionState, SessionStatus, Verdict};
use std::path::PathBuf;
use std::process::Command;
use tempfile::TempDir;

fn policy_path() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("..")
        .join("..")
        .join("config")
        .join("focus_policy.toml")
}

#[test]
fn integration_focus_guard_full_study_lifecycle_with_hdd_cooldown() {
    let temp = TempDir::new().unwrap();
    let state_dir = temp.path().join("state");
    let cfg = policy_path();
    assert!(cfg.exists(), "focus_policy.toml must exist at {cfg:?}");

    let bin = env!("CARGO_BIN_EXE_focus-guard");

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
    assert_eq!(session.subject, "Toán 12");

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

    // 3. Blocked domain: tiktok.com (first check writes log)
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
    assert!(tiktok.log_written);

    // 4. Repeat tiktok.com immediately -> suppressed by 30s HDD cooldown
    let tiktok_repeat = Command::new(bin)
        .args(["check-target", "tiktok.com", "--config"])
        .arg(&cfg)
        .arg("--state-dir")
        .arg(&state_dir)
        .args(["--dry-run", "--json"])
        .output()
        .unwrap();
    assert!(tiktok_repeat.status.success());
    let tiktok2: CheckResult = serde_json::from_slice(&tiktok_repeat.stdout).unwrap();
    assert_eq!(tiktok2.verdict, Verdict::Block);
    assert!(!tiktok2.log_written);

    // 5. Allowed study domain: olm.vn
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

    // 6. Blocked game process: LeagueClient.exe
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

    // 7. Inspect logs -> 4 events (tiktok repeat was skipped)
    let logs_out = Command::new(bin)
        .args(["logs", "--state-dir"])
        .arg(&state_dir)
        .args(["--limit", "10", "--json"])
        .output()
        .unwrap();
    assert!(logs_out.status.success());
    let events: Vec<FocusEvent> = serde_json::from_slice(&logs_out.stdout).unwrap();
    assert_eq!(events.len(), 4);

    // 8. Stop session
    let stop_out = Command::new(bin)
        .args(["stop", "--state-dir"])
        .arg(&state_dir)
        .args(["--dry-run", "--json"])
        .output()
        .unwrap();
    assert!(stop_out.status.success());
    let stopped: SessionStatus = serde_json::from_slice(&stop_out.stdout).unwrap();
    assert!(!stopped.active);
}
