use edu_exe_runner::RunReport;
use std::fs;
use std::process::Command;
use tempfile::TempDir;

#[test]
fn integration_runner_dry_run_low_ram_and_idempotent_hdd() {
    let temp = TempDir::new().unwrap();
    let exe_path = temp.path().join("Phan_Mem_Hoa_Hoc_11.exe");
    fs::write(&exe_path, b"MZ\x90\x00EduOS integration exe").unwrap();

    let prefix_root = temp.path().join("prefixes");
    let desktop_dir = temp.path().join("applications");

    let bin = env!("CARGO_BIN_EXE_edu-exe-runner");
    let output = Command::new(bin)
        .arg(&exe_path)
        .arg("--dry-run")
        .arg("--low-ram")
        .arg("--win-version")
        .arg("win10")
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
    assert!(report.low_ram_mode);
    assert!(report.prefix_metadata_written);
    assert!(report.desktop_file_written);
    assert_eq!(
        report.wine_env.get("MESA_GLSL_CACHE_DISABLE").map(String::as_str),
        Some("1")
    );
    assert_eq!(
        report.wine_env.get("WINE_LARGE_ADDRESS_AWARE").map(String::as_str),
        Some("0")
    );
    assert!(report.prefix_dir.join("eduos-prefix.json").exists());

    let desktop_file = report.desktop_file.expect("desktop file should be created");
    assert!(desktop_file.exists());
    let desktop_text = fs::read_to_string(&desktop_file).unwrap();
    assert!(desktop_text.contains("Terminal=false"));
    assert!(desktop_text.contains("X-EduOS-Locale=vi_VN.UTF-8"));

    // Run again to verify HDD write skipping
    let second = Command::new(bin)
        .arg(&exe_path)
        .arg("--dry-run")
        .arg("--low-ram")
        .arg("--prefix-root")
        .arg(&prefix_root)
        .arg("--desktop-dir")
        .arg(&desktop_dir)
        .arg("--json")
        .output()
        .unwrap();
    assert!(second.status.success());
    let report2: RunReport = serde_json::from_slice(&second.stdout).unwrap();
    assert!(!report2.prefix_metadata_written);
    assert!(!report2.desktop_file_written);
}

#[test]
fn integration_runner_blocks_path_traversal() {
    let temp = TempDir::new().unwrap();
    let prefix_root = temp.path().join("prefixes");
    let desktop_dir = temp.path().join("applications");

    let bin = env!("CARGO_BIN_EXE_edu-exe-runner");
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
