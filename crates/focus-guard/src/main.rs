use chrono::Utc;
use focus_guard::{
    check_target_and_log_opts, default_state_dir, get_status, read_recent_events, resolve_policy,
    start_session, stop_session,
};
use std::env;
use std::path::PathBuf;
use std::process;

fn print_help() {
    println!(
        "focus-guard - Bo bao ve tap trung hoc tap cua EduOS (toi uu 4GB RAM / HDD)\n\n\
SU DUNG:\n  \
focus-guard start --subject <mon> --minutes <phut> [--state-dir <dir>] [--dry-run] [--json]\n  \
focus-guard status [--state-dir <dir>] [--json]\n  \
focus-guard stop [--state-dir <dir>] [--reason <text>] [--dry-run] [--json]\n  \
focus-guard check-target <process_or_domain> [--config <path>] [--state-dir <dir>] [--log-blocks-only] [--dry-run] [--json]\n  \
focus-guard logs [--state-dir <dir>] [--limit <n>] [--json]\n  \
focus-guard --help"
    );
}

fn require_value<'a>(args: &'a [String], idx: &mut usize, flag: &str) -> Result<&'a str, String> {
    *idx += 1;
    args.get(*idx)
        .map(String::as_str)
        .ok_or_else(|| format!("Thieu gia tri cho {flag}"))
}

fn main() {
    let args: Vec<String> = env::args().skip(1).collect();
    if args.is_empty() || args[0] == "-h" || args[0] == "--help" {
        print_help();
        return;
    }

    let subcmd = args[0].as_str();
    let rest = &args[1..];
    if rest.iter().any(|a| a == "-h" || a == "--help") {
        print_help();
        return;
    }

    let mut state_dir = default_state_dir();
    let mut json_output = false;
    let mut dry_run = false;
    let mut log_blocks_only = false;
    let mut subject: Option<String> = None;
    let mut minutes: Option<u64> = None;
    let mut reason: Option<String> = None;
    let mut config_path: Option<PathBuf> = None;
    let mut target: Option<String> = None;
    let mut limit: usize = 20;

    let mut i = 0;
    while i < rest.len() {
        let arg = rest[i].as_str();
        match arg {
            "--json" => json_output = true,
            "--dry-run" => dry_run = true,
            "--log-blocks-only" => log_blocks_only = true,
            "--state-dir" => match require_value(rest, &mut i, "--state-dir") {
                Ok(v) => state_dir = PathBuf::from(v),
                Err(e) => {
                    eprintln!("[focus-guard] {e}");
                    process::exit(2);
                }
            },
            "--subject" => match require_value(rest, &mut i, "--subject") {
                Ok(v) => subject = Some(v.to_string()),
                Err(e) => {
                    eprintln!("[focus-guard] {e}");
                    process::exit(2);
                }
            },
            "--minutes" => match require_value(rest, &mut i, "--minutes") {
                Ok(v) => match v.parse::<u64>() {
                    Ok(m) if (1..=480).contains(&m) => minutes = Some(m),
                    Ok(_) => {
                        eprintln!("[focus-guard] Gia tri --minutes phai trong khoang 1..=480 phut: {v}");
                        process::exit(2);
                    }
                    Err(_) => {
                        eprintln!("[focus-guard] Gia tri --minutes khong hop le (phai la so nguyen 1..=480): {v}");
                        process::exit(2);
                    }
                },
                Err(e) => {
                    eprintln!("[focus-guard] {e}");
                    process::exit(2);
                }
            },
            "--reason" => match require_value(rest, &mut i, "--reason") {
                Ok(v) => reason = Some(v.to_string()),
                Err(e) => {
                    eprintln!("[focus-guard] {e}");
                    process::exit(2);
                }
            },
            "--config" => match require_value(rest, &mut i, "--config") {
                Ok(v) => config_path = Some(PathBuf::from(v)),
                Err(e) => {
                    eprintln!("[focus-guard] {e}");
                    process::exit(2);
                }
            },
            "--limit" => match require_value(rest, &mut i, "--limit") {
                Ok(v) => match v.parse::<usize>() {
                    Ok(n) => limit = n,
                    Err(_) => {
                        eprintln!("[focus-guard] Gia tri --limit khong hop le: {v}");
                        process::exit(2);
                    }
                },
                Err(e) => {
                    eprintln!("[focus-guard] {e}");
                    process::exit(2);
                }
            },
            other if other.starts_with('-') => {
                eprintln!("[focus-guard] Tham so khong hop le: {other}");
                process::exit(2);
            }
            positional => {
                if target.is_none() {
                    target = Some(positional.to_string());
                } else {
                    eprintln!("[focus-guard] Tham so du thua: {positional}");
                    process::exit(2);
                }
            }
        }
        i += 1;
    }

    let now = Utc::now();

    match subcmd {
        "start" => {
            let subj = subject.unwrap_or_default();
            let mins = minutes.unwrap_or(45);
            match start_session(&state_dir, &subj, mins, dry_run, now) {
                Ok(state) => {
                    if json_output {
                        println!("{}", serde_json::to_string_pretty(&state).unwrap());
                    } else {
                        println!("=== EduOS Focus Guard: BAT DAU PHIEN HOC ===");
                        println!("Mon hoc     : {}", state.subject);
                        println!("Thoi luong  : {} phut", state.planned_minutes);
                        println!("Ma phien    : {}", state.session_id);
                        println!("Ket thuc luc: {}", state.ends_at.to_rfc3339());
                        println!(
                            "Che do      : {}",
                            if state.dry_run { "DRY-RUN" } else { "LIVE" }
                        );
                    }
                }
                Err(err) => {
                    eprintln!("[focus-guard] Loi bat dau phien hoc: {err}");
                    process::exit(1);
                }
            }
        }
        "status" => match get_status(&state_dir, now) {
            Ok(status) => {
                if json_output {
                    println!("{}", serde_json::to_string_pretty(&status).unwrap());
                } else {
                    println!("=== EduOS Focus Guard: TRANG THAI PHIEN HOC ===");
                    println!("Dang hoat dong : {}", status.active);
                    if let Some(subj) = status.subject {
                        println!("Mon hoc        : {subj}");
                    }
                    println!(
                        "Con lai        : {} ({}s)",
                        status.remaining_formatted, status.remaining_seconds
                    );
                    println!("Tien do        : {:.1}%", status.progress_percent);
                    println!("Dry-run        : {}", status.dry_run);
                }
            }
            Err(err) => {
                eprintln!("[focus-guard] Loi doc trang thai: {err}");
                process::exit(1);
            }
        },
        "stop" => match stop_session(&state_dir, reason.as_deref(), dry_run, now) {
            Ok(status) => {
                if json_output {
                    println!("{}", serde_json::to_string_pretty(&status).unwrap());
                } else {
                    println!("=== EduOS Focus Guard: KET THUC PHIEN HOC ===");
                    if let Some(subj) = status.subject {
                        println!("Mon hoc  : {subj}");
                    }
                    println!("Trang thai: Da dung (active={})", status.active);
                    println!("Tien do   : {:.1}%", status.progress_percent);
                }
            }
            Err(err) => {
                eprintln!("[focus-guard] Loi ket thuc phien hoc: {err}");
                process::exit(1);
            }
        },
        "check-target" => {
            let Some(t) = target else {
                eprintln!("[focus-guard] Thieu <process_or_domain> cho lenh check-target");
                process::exit(2);
            };
            let policy = match resolve_policy(config_path.as_deref()) {
                Ok(p) => p,
                Err(err) => {
                    eprintln!("[focus-guard] {err}");
                    process::exit(1);
                }
            };
            match check_target_and_log_opts(&state_dir, &policy, &t, dry_run, log_blocks_only, now)
            {
                Ok(res) => {
                    if json_output {
                        println!("{}", serde_json::to_string_pretty(&res).unwrap());
                    } else {
                        let log_note = if res.log_written {
                            "logged"
                        } else {
                            "hdd-skip"
                        };
                        println!(
                            "[{}] target={} -> {} ({}) | {}",
                            res.verdict, res.normalized_target, res.action, log_note, res.reason
                        );
                    }
                }
                Err(err) => {
                    eprintln!("[focus-guard] Loi kiem tra muc tieu: {err}");
                    process::exit(1);
                }
            }
        }
        "logs" => match read_recent_events(&state_dir, limit) {
            Ok(events) => {
                if json_output {
                    println!("{}", serde_json::to_string_pretty(&events).unwrap());
                } else {
                    println!("=== EduOS Focus Guard: NHAT KY SU KIEN ({}) ===", events.len());
                    for evt in events {
                        let target_str = evt.target.as_deref().unwrap_or("-");
                        println!(
                            "{} | {} | target={} | {} | {}",
                            evt.timestamp.to_rfc3339(),
                            evt.event_type,
                            target_str,
                            evt.action,
                            evt.reason
                        );
                    }
                }
            }
            Err(err) => {
                eprintln!("[focus-guard] Loi doc log: {err}");
                process::exit(1);
            }
        },
        other => {
            eprintln!("[focus-guard] Lenh khong hop le: {other}");
            print_help();
            process::exit(2);
        }
    }
}
