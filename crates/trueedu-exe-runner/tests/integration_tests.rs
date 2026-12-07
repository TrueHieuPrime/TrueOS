use std::fs;
use std::process::Command;
use tempfile::TempDir;
use trueedu_exe_runner::RunReport;

#[test]
fn integration_runner_dry_run_creates_prefix_and_desktop() {
    let temp = TempDir::new().unwrap();
    let exe_path = temp.path().join("Phan_Mem_Hoa_Hoc_11.exe");
    fs::write(&exe_path, b"MZ\x90\x00TrueEdu integration exe").unwrap();

    let prefix_root = temp.path().join("prefixes");
    let desktop_dir = temp.path().join("applications");

    let bin = env!("CARGO_BIN_EXE_trueedu-exe-runner");
    let output = Command::new(bin)
        .arg(&exe_path)
        .arg("--dry-run")
        .arg("--win-version")
        .arg("win11")
        .arg("--prefix-root")
        .arg(&prefix_root)
        .arg("--desktop-dir")
        .arg(&desktop_dir)
        .arg("--json")
        .output()
        .unwrap();

    assert!(
        output.status.success(),
        "stderr: {}",
        String::from_utf8_lossy(&output.stderr)
    );

    let report: RunReport = serde_json::from_slice(&output.stdout).unwrap();
    assert_eq!(report.app_slug, "phan-mem-hoa-hoc-11");
    assert_eq!(report.win_version, "win11");
    assert!(report.has_mz_header);
    assert!(report.prefix_dir.join("trueedu-prefix.json").exists());

    let desktop_file = report.desktop_file.expect("desktop file should be created");
    assert!(desktop_file.exists());
    let desktop_text = fs::read_to_string(&desktop_file).unwrap();
    assert!(desktop_text.contains("Terminal=false"));
    assert!(desktop_text.contains("X-TrueEdu-Locale=vi_VN.UTF-8"));
    assert!(desktop_text.contains("X-TrueEdu-WinVersion=win11"));
}

#[test]
fn integration_runner_blocks_path_traversal() {
    let temp = TempDir::new().unwrap();
    let prefix_root = temp.path().join("prefixes");
    let desktop_dir = temp.path().join("applications");

    let bin = env!("CARGO_BIN_EXE_trueedu-exe-runner");
    let output = Command::new(bin)
        .arg("../outside.exe")
        .arg("--dry-run")
        .arg("--prefix-root")
        .arg(&prefix_root)
        .arg("--desktop-dir")
        .arg(&desktop_dir)
        .output()
        .unwrap();

    assert!(!output.status.success());
    assert!(!prefix_root.exists());
    assert!(!desktop_dir.exists());
}
