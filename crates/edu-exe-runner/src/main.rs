use edu_exe_runner::{
    default_desktop_dir, default_prefix_root, run, ExecutionMode, RunnerConfig,
};
use std::env;
use std::path::PathBuf;
use std::process;

fn print_help() {
    println!(
        "edu-exe-runner - Trinh chay .exe co lap Zero-Terminal cua EduOS (toi uu 4GB RAM / HDD)\n\n\
SU DUNG:\n  edu-exe-runner <exe_path> [TUY CHON] [-- <extra_args...>]\n\n\
TUY CHON:\n  --dry-run                Chay thu an toan, tao prefix & .desktop khong khoi chay Wine that\n  \
--prefix-root <dir>      Thu muc goc cho Wine prefix (mac dinh: ~/.local/share/eduos/prefixes)\n  \
--desktop-dir <dir>      Thu muc luu .desktop shortcut (mac dinh: ~/.local/share/applications)\n  \
--app-name <name>        Dat ten ung dung tuy chon\n  \
--win-version <ver>      Phien ban Windows mo phong: win10 | win11 | win7 (mac dinh: win10)\n  \
--low-ram                Bat toi uu 4GB RAM / 1TB HDD (mac dinh bat)\n  \
--no-low-ram             Tat gioi han RAM/cache toi uu\n  \
--no-desktop             Khong tao file .desktop shortcut\n  \
--json                   Xuat ket qua dang JSON\n  \
-h, --help               Hien thi huong dan"
    );
}

fn parse_args() -> Result<(RunnerConfig, bool), String> {
    let args: Vec<String> = env::args().skip(1).collect();
    if args.is_empty() || args.iter().any(|a| a == "-h" || a == "--help") {
        return Err("HELP".to_string());
    }

    let mut exe_path: Option<PathBuf> = None;
    let mut prefix_root = default_prefix_root();
    let mut desktop_dir = default_desktop_dir();
    let mut app_name_override: Option<String> = None;
    let mut win_version = "win10".to_string();
    let mut low_ram_mode = true;
    let mut dry_run = false;
    let mut create_desktop = true;
    let mut json_output = false;
    let mut extra_args = Vec::new();

    let mut i = 0;
    while i < args.len() {
        let arg = &args[i];
        if arg == "--" {
            extra_args.extend(args[i + 1..].iter().cloned());
            break;
        }
        match arg.as_str() {
            "--dry-run" => dry_run = true,
            "--no-desktop" => create_desktop = false,
            "--low-ram" => low_ram_mode = true,
            "--no-low-ram" => low_ram_mode = false,
            "--json" => json_output = true,
            "--prefix-root" => {
                i += 1;
                let val = args.get(i).ok_or("Thieu gia tri cho --prefix-root")?;
                prefix_root = PathBuf::from(val);
            }
            "--desktop-dir" => {
                i += 1;
                let val = args.get(i).ok_or("Thieu gia tri cho --desktop-dir")?;
                desktop_dir = PathBuf::from(val);
            }
            "--app-name" => {
                i += 1;
                let val = args.get(i).ok_or("Thieu gia tri cho --app-name")?;
                app_name_override = Some(val.clone());
            }
            "--win-version" => {
                i += 1;
                let val = args.get(i).ok_or("Thieu gia tri cho --win-version")?;
                win_version = val.clone();
            }
            other if other.starts_with('-') => {
                return Err(format!("Tham so khong hop le: {other}"));
            }
            positional => {
                if exe_path.is_none() {
                    exe_path = Some(PathBuf::from(positional));
                } else {
                    extra_args.push(positional.to_string());
                }
            }
        }
        i += 1;
    }

    let exe_path = exe_path.ok_or("Thieu duong dan toi tep .exe")?;
    Ok((
        RunnerConfig {
            exe_path,
            prefix_root,
            desktop_dir,
            app_name_override,
            win_version,
            low_ram_mode,
            dry_run,
            create_desktop,
            extra_args,
            wine_bin_override: None,
        },
        json_output,
    ))
}

fn main() {
    let (config, json_output) = match parse_args() {
        Ok(res) => res,
        Err(msg) if msg == "HELP" => {
            print_help();
            return;
        }
        Err(err) => {
            eprintln!("[edu-exe-runner] Loi tham so: {err}");
            process::exit(2);
        }
    };

    match run(&config) {
        Ok(report) => {
            if json_output {
                let text = serde_json::to_string_pretty(&report)
                    .unwrap_or_else(|e| format!("{{\"error\": \"{e}\"}}"));
                println!("{text}");
            } else {
                let mode_str = match report.execution_mode {
                    ExecutionMode::Live => "LIVE (Wine)",
                    ExecutionMode::DryRun => "DRY-RUN (An toan / Mo phong)",
                    ExecutionMode::SimulatedNoWine => "SIMULATED (Chua cai Wine)",
                };
                println!("=== EduOS Zero-Terminal .exe Runner ===");
                println!("Ung dung      : {} (slug: {})", report.app_name, report.app_slug);
                println!(
                    "File .exe     : {} (MZ header: {}, Win: {})",
                    report.exe_path.display(),
                    report.has_mz_header,
                    report.win_version
                );
                println!(
                    "Wine Prefix   : {} (ghi dia moi: {})",
                    report.prefix_dir.display(),
                    report.prefix_metadata_written
                );
                println!(
                    "Toi uu 4GB/HDD: low_ram_mode={}, MESA_GLSL_CACHE_DISABLE={}",
                    report.low_ram_mode,
                    report
                        .wine_env
                        .get("MESA_GLSL_CACHE_DISABLE")
                        .map(String::as_str)
                        .unwrap_or("0")
                );
                println!(
                    "Locale env    : LANG={}, LC_ALL={}",
                    report.wine_env.get("LANG").map(String::as_str).unwrap_or(""),
                    report
                        .wine_env
                        .get("LC_ALL")
                        .map(String::as_str)
                        .unwrap_or("")
                );
                if let Some(ref desk) = report.desktop_file {
                    println!(
                        "Desktop Entry : {} (ghi dia moi: {})",
                        desk.display(),
                        report.desktop_file_written
                    );
                }
                println!("Che do chay   : {mode_str}");
                println!("Lenh du kien  : {}", report.command_preview);
                for warn in &report.warnings {
                    println!("Canh bao      : {warn}");
                }
            }
        }
        Err(err) => {
            if json_output {
                let err_json = serde_json::json!({
                    "ok": false,
                    "error": err.to_string()
                });
                eprintln!("{err_json}");
            } else {
                eprintln!("[edu-exe-runner] Tu choi thuc thi: {err}");
            }
            process::exit(1);
        }
    }
}
