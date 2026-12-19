//! Focus Guard — NOI BO danh gia (evaluate) muc tieu va ghi event log.
//!
//! QUAN TRONG (su that ve pham vi):
//! - Focus Guard KHONG chan ung dung/tien trinh, KHONG chan mang/mien,
//!   KHONG kill process, KHONG dung iptables/nftables/hosts/cgroup/job control.
//! - Moi duong di (ke ca khi KHONG truyen `--dry-run`) deu la dry-run ve mat
//!   hanh dong he thong: no chi tinh toan verdict va ghi log.
//! - Muon chan that can mot privileged helper / OS-level policy rieng
//!   (ngoai pham vi crate nay).
//! - Moi output JSON deu co `enforcement: "simulate"` de client khong nham
//!   sang che do chan that. Truong `dry_run` giu nguyen nghia cu (flag CLI).

use chrono::{DateTime, Duration, Utc};
use serde::{Deserialize, Serialize};
use std::fmt;
use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::{Path, PathBuf};

/// Che do thuc thi cua Focus Guard. Hien tai LUON la "simulate" vi crate
/// nay khong thuc thi chan (khong iptables/hosts/kill/cgroup).
pub const ENFORCEMENT_MODE: &str = "simulate";

fn default_enforcement() -> String {
    ENFORCEMENT_MODE.to_string()
}

#[derive(Debug)]
pub enum FocusError {
    InvalidInput(String),
    ConfigError(String),
    Io(std::io::Error),
    Json(serde_json::Error),
}

impl fmt::Display for FocusError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            FocusError::InvalidInput(msg) => write!(f, "Tham so khong hop le: {msg}"),
            FocusError::ConfigError(msg) => write!(f, "Loi cau hinh policy: {msg}"),
            FocusError::Io(err) => write!(f, "Loi nhap/xuat he thong: {err}"),
            FocusError::Json(err) => write!(f, "Loi du lieu JSON: {err}"),
        }
    }
}

impl std::error::Error for FocusError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            FocusError::Io(err) => Some(err),
            FocusError::Json(err) => Some(err),
            _ => None,
        }
    }
}

impl From<std::io::Error> for FocusError {
    fn from(value: std::io::Error) -> Self {
        FocusError::Io(value)
    }
}

impl From<serde_json::Error> for FocusError {
    fn from(value: serde_json::Error) -> Self {
        FocusError::Json(value)
    }
}

fn default_policy_name() -> String {
    "EduOS Built-in Study Policy".to_string()
}

fn default_log_cooldown_secs() -> i64 {
    30
}

fn default_max_log_bytes() -> usize {
    262_144
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(default)]
pub struct FocusPolicy {
    #[serde(default = "default_policy_name")]
    pub policy_name: String,
    pub strict_mode: bool,
    #[serde(default = "default_log_cooldown_secs")]
    pub log_cooldown_secs: i64,
    pub log_only_blocked: bool,
    #[serde(default = "default_max_log_bytes")]
    pub max_log_bytes: usize,
    pub whitelist_processes: Vec<String>,
    pub whitelist_domains: Vec<String>,
    pub blacklist_processes: Vec<String>,
    pub blacklist_domains: Vec<String>,
}

impl Default for FocusPolicy {
    fn default() -> Self {
        default_policy()
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SessionState {
    pub session_id: String,
    pub subject: String,
    pub planned_minutes: u64,
    pub started_at: DateTime<Utc>,
    pub ends_at: DateTime<Utc>,
    pub active: bool,
    pub dry_run: bool,
    pub stopped_at: Option<DateTime<Utc>>,
    pub stop_reason: Option<String>,
    /// Luon la "simulate": Focus Guard khong thuc thi chan (xem ENFORCEMENT_MODE).
    #[serde(default = "default_enforcement")]
    pub enforcement: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SessionStatus {
    pub active: bool,
    pub expired: bool,
    /// true khi KHONG co phien nao dang chay (active == false), bat ke ly do
    /// (het gio / dung thu cong / chua tung co phien). Giup client khong nham
    /// lan giua 'phien het han' va 'phien bi dung'.
    #[serde(default)]
    pub ended: bool,
    pub subject: Option<String>,
    pub session_id: Option<String>,
    pub planned_minutes: u64,
    pub elapsed_seconds: i64,
    pub remaining_seconds: i64,
    pub remaining_formatted: String,
    pub progress_percent: f64,
    pub dry_run: bool,
    /// Luon la "simulate": khong co enforcement that su.
    #[serde(default = "default_enforcement")]
    pub enforcement: String,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "UPPERCASE")]
pub enum Verdict {
    Allow,
    Block,
    Warn,
}

impl fmt::Display for Verdict {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Verdict::Allow => write!(f, "ALLOW"),
            Verdict::Block => write!(f, "BLOCK"),
            Verdict::Warn => write!(f, "WARN"),
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CheckResult {
    pub target: String,
    pub normalized_target: String,
    pub verdict: Verdict,
    pub action: String,
    pub reason: String,
    pub matched_rule: Option<String>,
    pub session_active: bool,
    pub subject: Option<String>,
    pub dry_run: bool,
    pub log_written: bool,
    pub log_suppressed_reason: Option<String>,
    pub timestamp: DateTime<Utc>,
    /// Luon la "simulate": verdict/action chi la danh gia, khong chan that.
    #[serde(default = "default_enforcement")]
    pub enforcement: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct FocusEvent {
    pub timestamp: DateTime<Utc>,
    pub event_type: String,
    pub subject: Option<String>,
    pub target: Option<String>,
    pub verdict: Option<Verdict>,
    pub action: String,
    pub reason: String,
    pub dry_run: bool,
    /// Luon la "simulate": su kien chi phan anh danh gia/ghi log, khong phai chan that.
    #[serde(default = "default_enforcement")]
    pub enforcement: String,
}

fn home_dir() -> PathBuf {
    if let Ok(home) = std::env::var("HOME") {
        let trimmed = home.trim();
        if !trimmed.is_empty() {
            return PathBuf::from(trimmed);
        }
    }
    if let Ok(profile) = std::env::var("USERPROFILE") {
        let trimmed = profile.trim();
        if !trimmed.is_empty() {
            return PathBuf::from(trimmed);
        }
    }
    if let (Ok(drive), Ok(path)) = (std::env::var("HOMEDRIVE"), std::env::var("HOMEPATH")) {
        let combined = format!("{drive}{path}");
        if !combined.trim().is_empty() {
            return PathBuf::from(combined);
        }
    }
    PathBuf::from(".")
}

pub fn default_state_dir() -> PathBuf {
    for key in ["EDUOS_FOCUS_STATE_DIR", "TRUEEDU_FOCUS_STATE_DIR"] {
        if let Ok(val) = std::env::var(key) {
            let trimmed = val.trim();
            if !trimmed.is_empty() {
                return PathBuf::from(trimmed);
            }
        }
    }
    home_dir()
        .join(".local")
        .join("share")
        .join("eduos")
        .join("focus-guard")
}

pub fn default_policy() -> FocusPolicy {
    FocusPolicy {
        policy_name: default_policy_name(),
        strict_mode: false,
        log_cooldown_secs: default_log_cooldown_secs(),
        log_only_blocked: false,
        max_log_bytes: default_max_log_bytes(),
        whitelist_processes: vec![
            "geogebra",
            "geogebra.exe",
            "libreoffice",
            "soffice.bin",
            "code",
            "code.exe",
            "anki",
            "obsidian",
            "okular",
            "evince",
            "edu-exe-runner",
            "edu-exe-runner.exe",
            "thonny",
            "stellarium",
            "python",
            "python3",
        ]
        .into_iter()
        .map(String::from)
        .collect(),
        whitelist_domains: vec![
            "olm.vn",
            "hocmai.vn",
            "vio.edu.vn",
            "khanacademy.org",
            "desmos.com",
            "geogebra.org",
            "wikipedia.org",
            "vi.wikipedia.org",
            "docs.python.org",
            "rust-lang.org",
            "classroom.google.com",
            "edu.youtube.com",
        ]
        .into_iter()
        .map(String::from)
        .collect(),
        blacklist_processes: vec![
            "steam",
            "steam.exe",
            "leagueclient",
            "leagueclient.exe",
            "valorant",
            "riotclientservices",
            "garena",
            "discord",
            "discord.exe",
            "epicgameslauncher",
            "robloxplayerbeta",
        ]
        .into_iter()
        .map(String::from)
        .collect(),
        blacklist_domains: vec![
            "tiktok.com",
            "facebook.com",
            "fb.com",
            "instagram.com",
            "youtube.com",
            "twitch.tv",
            "netflix.com",
            "shopee.vn",
            "garena.vn",
            "reddit.com",
            "x.com",
            "twitter.com",
            "zingmp3.vn",
        ]
        .into_iter()
        .map(String::from)
        .collect(),
    }
}

pub fn load_policy(path: &Path) -> Result<FocusPolicy, FocusError> {
    let raw = fs::read_to_string(path)?;
    let ext = path
        .extension()
        .and_then(|e| e.to_str())
        .map(|s| s.to_ascii_lowercase())
        .unwrap_or_default();

    if ext == "json" {
        if let Ok(policy) = serde_json::from_str::<FocusPolicy>(&raw) {
            return Ok(policy);
        }
        return toml::from_str::<FocusPolicy>(&raw)
            .map_err(|e| FocusError::ConfigError(e.to_string()));
    }

    if ext == "toml" {
        if let Ok(policy) = toml::from_str::<FocusPolicy>(&raw) {
            return Ok(policy);
        }
        return serde_json::from_str::<FocusPolicy>(&raw)
            .map_err(|e| FocusError::ConfigError(e.to_string()));
    }

    if let Ok(policy) = toml::from_str::<FocusPolicy>(&raw) {
        return Ok(policy);
    }
    serde_json::from_str::<FocusPolicy>(&raw).map_err(|e| FocusError::ConfigError(e.to_string()))
}

pub fn resolve_policy(config_override: Option<&Path>) -> Result<FocusPolicy, FocusError> {
    if let Some(path) = config_override {
        return load_policy(path);
    }
    for key in ["EDUOS_FOCUS_CONFIG", "TRUEEDU_FOCUS_CONFIG"] {
        if let Ok(env_cfg) = std::env::var(key) {
            let trimmed = env_cfg.trim();
            if !trimmed.is_empty() {
                let p = PathBuf::from(trimmed);
                if p.exists() {
                    return load_policy(&p);
                }
            }
        }
    }
    let local_cfg = Path::new("config").join("focus_policy.toml");
    if local_cfg.exists() {
        return load_policy(&local_cfg);
    }
    Ok(default_policy())
}

pub fn normalize_target(raw: &str) -> String {
    let trimmed = raw.trim().to_ascii_lowercase();
    if trimmed.is_empty() {
        return String::new();
    }

    let looks_like_filesystem_path = trimmed.contains('\\')
        || trimmed.starts_with('/')
        || (trimmed.len() >= 3
            && trimmed.as_bytes()[0].is_ascii_alphabetic()
            && trimmed.as_bytes()[1] == b':');

    if looks_like_filesystem_path {
        let basename = trimmed
            .rsplit(['/', '\\'])
            .next()
            .unwrap_or(&trimmed)
            .trim();
        return basename.to_string();
    }

    let without_scheme = if let Some(pos) = trimmed.find("://") {
        &trimmed[pos + 3..]
    } else {
        trimmed.as_str()
    };

    let host_and_port = without_scheme
        .split(['/', '?', '#'])
        .next()
        .unwrap_or(without_scheme);

    let host_only = match host_and_port.rsplit_once(':') {
        Some((host, port)) if !port.is_empty() && port.chars().all(|c| c.is_ascii_digit()) => {
            host
        }
        _ => host_and_port,
    };

    host_only.trim_end_matches('.').to_string()
}

pub fn target_matches_domain(normalized: &str, domain_rule: &str) -> bool {
    let rule = domain_rule
        .trim()
        .to_ascii_lowercase()
        .trim_end_matches('.')
        .to_string();
    if normalized.is_empty() || rule.is_empty() {
        return false;
    }
    normalized == rule || normalized.ends_with(&format!(".{rule}"))
}

pub fn target_matches_process(normalized: &str, proc_rule: &str) -> bool {
    let rule = proc_rule.trim().to_ascii_lowercase();
    if normalized.is_empty() || rule.is_empty() {
        return false;
    }
    if normalized == rule {
        return true;
    }
    let norm_stem = normalized.strip_suffix(".exe").unwrap_or(normalized);
    let rule_stem = rule.strip_suffix(".exe").unwrap_or(&rule);
    norm_stem == rule_stem
}

fn session_file_path(state_dir: &Path) -> PathBuf {
    state_dir.join("session.json")
}

fn events_file_path(state_dir: &Path) -> PathBuf {
    state_dir.join("events.jsonl")
}

fn read_session(state_dir: &Path) -> Result<Option<SessionState>, FocusError> {
    let path = session_file_path(state_dir);
    if !path.exists() {
        return Ok(None);
    }
    let raw = fs::read_to_string(path)?;
    let state: SessionState = serde_json::from_str(&raw)?;
    Ok(Some(state))
}

fn write_session(state_dir: &Path, state: &SessionState) -> Result<(), FocusError> {
    fs::create_dir_all(state_dir)?;
    let json = serde_json::to_string_pretty(state)?;
    fs::write(session_file_path(state_dir), json)?;
    Ok(())
}

fn rotate_events_if_needed(events_path: &Path, max_bytes: usize) -> Result<(), FocusError> {
    if max_bytes == 0 || !events_path.exists() {
        return Ok(());
    }
    let meta = fs::metadata(events_path)?;
    if meta.len() as usize <= max_bytes {
        return Ok(());
    }

    let content = fs::read_to_string(events_path)?;
    let target_bytes = (max_bytes * 3 / 4).max(128).min(max_bytes);
    let mut kept_rev: Vec<&str> = Vec::new();
    let mut running_bytes = 0usize;

    for line in content.lines().rev() {
        let trimmed = line.trim();
        if trimmed.is_empty() {
            continue;
        }
        let needed = trimmed.len() + 1;
        if running_bytes + needed > target_bytes && !kept_rev.is_empty() {
            break;
        }
        if needed <= max_bytes {
            kept_rev.push(trimmed);
            running_bytes += needed;
        }
    }

    kept_rev.reverse();
    let new_body = if kept_rev.is_empty() {
        String::new()
    } else {
        format!("{}\n", kept_rev.join("\n"))
    };
    fs::write(events_path, new_body)?;
    Ok(())
}

fn append_event(
    state_dir: &Path,
    event: &FocusEvent,
    max_log_bytes: usize,
) -> Result<(), FocusError> {
    fs::create_dir_all(state_dir)?;
    let events_path = events_file_path(state_dir);
    let line = serde_json::to_string(event)?;
    {
        let mut file = OpenOptions::new()
            .create(true)
            .append(true)
            .open(&events_path)?;
        writeln!(file, "{line}")?;
    }
    rotate_events_if_needed(&events_path, max_log_bytes)?;
    Ok(())
}

fn format_duration(seconds: i64) -> String {
    let clamped = seconds.max(0);
    let hours = clamped / 3600;
    let mins = (clamped % 3600) / 60;
    let secs = clamped % 60;
    if hours > 0 {
        format!("{hours:02}:{mins:02}:{secs:02}")
    } else {
        format!("{mins:02}:{secs:02}")
    }
}

pub fn start_session(
    state_dir: &Path,
    subject: &str,
    minutes: u64,
    dry_run: bool,
    now: DateTime<Utc>,
) -> Result<SessionState, FocusError> {
    let clean_subject = subject.trim();
    if clean_subject.is_empty() {
        return Err(FocusError::InvalidInput(
            "Ten mon hoc (--subject) khong duoc de trong.".to_string(),
        ));
    }
    if minutes == 0 || minutes > 480 {
        return Err(FocusError::InvalidInput(
            "Thoi luong phien hoc (--minutes) phai trong khoang 1..=480 phut.".to_string(),
        ));
    }

    let ends_at = now + Duration::minutes(minutes as i64);
    let session = SessionState {
        session_id: format!("eduos-{}", now.format("%Y%m%d-%H%M%S")),
        subject: clean_subject.to_string(),
        planned_minutes: minutes,
        started_at: now,
        ends_at,
        active: true,
        dry_run,
        stopped_at: None,
        stop_reason: None,
        enforcement: default_enforcement(),
    };

    write_session(state_dir, &session)?;
    append_event(
        state_dir,
        &FocusEvent {
            timestamp: now,
            event_type: "SESSION_START".to_string(),
            subject: Some(session.subject.clone()),
            target: None,
            verdict: None,
            action: if dry_run {
                "SESSION_STARTED (dry-run)".to_string()
            } else {
                "SESSION_STARTED".to_string()
            },
            reason: format!(
                "Bat dau phien hoc mon {} trong {} phut",
                session.subject, session.planned_minutes
            ),
            dry_run,
            enforcement: default_enforcement(),
        },
        default_max_log_bytes(),
    )?;

    Ok(session)
}

pub fn compute_session_status(session: Option<&SessionState>, now: DateTime<Utc>) -> SessionStatus {
    let Some(s) = session else {
        return SessionStatus {
            active: false,
            expired: false,
            subject: None,
            session_id: None,
            planned_minutes: 0,
            elapsed_seconds: 0,
            remaining_seconds: 0,
            remaining_formatted: "00:00".to_string(),
            progress_percent: 0.0,
            dry_run: false,
            ended: true,
            enforcement: default_enforcement(),
        };
    };

    let total_seconds = (s.ends_at - s.started_at).num_seconds().max(1);

    if !s.active {
        let end_ref = s.stopped_at.unwrap_or(now);
        let elapsed = (end_ref - s.started_at)
            .num_seconds()
            .clamp(0, total_seconds);
        let pct = ((elapsed as f64 / total_seconds as f64) * 1000.0).round() / 10.0;
        return SessionStatus {
            active: false,
            expired: false,
            subject: Some(s.subject.clone()),
            session_id: Some(s.session_id.clone()),
            planned_minutes: s.planned_minutes,
            elapsed_seconds: elapsed,
            remaining_seconds: 0,
            remaining_formatted: "00:00".to_string(),
            progress_percent: pct,
            dry_run: s.dry_run,
            ended: true,
            enforcement: default_enforcement(),
        };
    }

    let remaining = (s.ends_at - now).num_seconds();
    if remaining <= 0 {
        return SessionStatus {
            active: false,
            expired: true,
            subject: Some(s.subject.clone()),
            session_id: Some(s.session_id.clone()),
            planned_minutes: s.planned_minutes,
            elapsed_seconds: total_seconds,
            remaining_seconds: 0,
            remaining_formatted: "00:00".to_string(),
            progress_percent: 100.0,
            dry_run: s.dry_run,
            ended: true,
            enforcement: default_enforcement(),
        };
    }

    let elapsed = (now - s.started_at)
        .num_seconds()
        .clamp(0, total_seconds);
    let pct = ((elapsed as f64 / total_seconds as f64) * 1000.0).round() / 10.0;

    SessionStatus {
        active: true,
        expired: false,
        subject: Some(s.subject.clone()),
        session_id: Some(s.session_id.clone()),
        planned_minutes: s.planned_minutes,
        elapsed_seconds: elapsed,
        remaining_seconds: remaining,
        remaining_formatted: format_duration(remaining),
        progress_percent: pct,
        dry_run: s.dry_run,
        ended: false,
        enforcement: default_enforcement(),
    }
}

fn load_and_refresh_session(
    state_dir: &Path,
    now: DateTime<Utc>,
) -> Result<Option<SessionState>, FocusError> {
    let Some(mut session) = read_session(state_dir)? else {
        return Ok(None);
    };

    if session.active && (session.ends_at - now).num_seconds() <= 0 {
        session.active = false;
        session.stopped_at = Some(now);
        session.stop_reason = Some("Het thoi gian phien hoc".to_string());
        write_session(state_dir, &session)?;
        append_event(
            state_dir,
            &FocusEvent {
                timestamp: now,
                event_type: "SESSION_EXPIRED".to_string(),
                subject: Some(session.subject.clone()),
                target: None,
                verdict: None,
                action: "SESSION_COMPLETED".to_string(),
                reason: "Phien hoc da hoan thanh het thoi luong du kien".to_string(),
                dry_run: session.dry_run,
                enforcement: default_enforcement(),
            },
            default_max_log_bytes(),
        )?;
    }

    Ok(Some(session))
}

pub fn get_status(state_dir: &Path, now: DateTime<Utc>) -> Result<SessionStatus, FocusError> {
    let raw = read_session(state_dir)?;
    let status = compute_session_status(raw.as_ref(), now);
    if status.expired {
        let _ = load_and_refresh_session(state_dir, now)?;
    }
    Ok(status)
}

pub fn stop_session(
    state_dir: &Path,
    reason: Option<&str>,
    dry_run: bool,
    now: DateTime<Utc>,
) -> Result<SessionStatus, FocusError> {
    let Some(mut session) = load_and_refresh_session(state_dir, now)? else {
        return Ok(compute_session_status(None, now));
    };

    if session.active {
        let stop_msg = reason
            .map(str::trim)
            .filter(|s| !s.is_empty())
            .unwrap_or("Nguoi dung ket thuc phien hoc")
            .to_string();
        let effective_dry_run = dry_run || session.dry_run;
        session.active = false;
        session.stopped_at = Some(now);
        session.stop_reason = Some(stop_msg.clone());
        write_session(state_dir, &session)?;
        append_event(
            state_dir,
            &FocusEvent {
                timestamp: now,
                event_type: "SESSION_STOP".to_string(),
                subject: Some(session.subject.clone()),
                target: None,
                verdict: None,
                action: if effective_dry_run {
                    "SESSION_STOPPED (dry-run)".to_string()
                } else {
                    "SESSION_STOPPED".to_string()
                },
                reason: stop_msg,
                dry_run: effective_dry_run,
                enforcement: default_enforcement(),
            },
            default_max_log_bytes(),
        )?;
    }

    Ok(compute_session_status(Some(&session), now))
}

pub fn evaluate_target(
    target: &str,
    policy: &FocusPolicy,
    session: Option<&SessionState>,
    dry_run: bool,
    now: DateTime<Utc>,
) -> CheckResult {
    let normalized = normalize_target(target);
    let status = compute_session_status(session, now);
    let effective_dry_run = dry_run || session.map(|s| s.dry_run).unwrap_or(false);

    if !status.active {
        return CheckResult {
            target: target.to_string(),
            normalized_target: normalized,
            verdict: Verdict::Allow,
            action: "ALLOWED".to_string(),
            reason: "Khong co phien hoc dang chay".to_string(),
            matched_rule: None,
            session_active: false,
            subject: status.subject,
            dry_run: effective_dry_run,
            log_written: false,
            log_suppressed_reason: None,
            timestamp: now,
            enforcement: default_enforcement(),
        };
    }

    for rule in &policy.whitelist_processes {
        if target_matches_process(&normalized, rule) {
            return CheckResult {
                target: target.to_string(),
                normalized_target: normalized,
                verdict: Verdict::Allow,
                action: "ALLOWED (whitelist)".to_string(),
                reason: format!("Cong cu hoc tap nam trong whitelist ({rule})"),
                matched_rule: Some(rule.clone()),
                session_active: true,
                subject: status.subject,
                dry_run: effective_dry_run,
                log_written: false,
                log_suppressed_reason: None,
                timestamp: now,
                enforcement: default_enforcement(),
            };
        }
    }

    for rule in &policy.whitelist_domains {
        if target_matches_domain(&normalized, rule) {
            return CheckResult {
                target: target.to_string(),
                normalized_target: normalized,
                verdict: Verdict::Allow,
                action: "ALLOWED (whitelist)".to_string(),
                reason: format!("Ten mien hoc tap nam trong whitelist ({rule})"),
                matched_rule: Some(rule.clone()),
                session_active: true,
                subject: status.subject,
                dry_run: effective_dry_run,
                log_written: false,
                log_suppressed_reason: None,
                timestamp: now,
                enforcement: default_enforcement(),
            };
        }
    }

    for rule in &policy.blacklist_processes {
        if target_matches_process(&normalized, rule) {
            return CheckResult {
                target: target.to_string(),
                normalized_target: normalized,
                verdict: Verdict::Block,
                action: if effective_dry_run {
                    "WOULD_BLOCK (dry-run)".to_string()
                } else {
                    "BLOCKED".to_string()
                },
                reason: format!("Tien trinh gay xao nhang trong gio hoc ({rule})"),
                matched_rule: Some(rule.clone()),
                session_active: true,
                subject: status.subject,
                dry_run: effective_dry_run,
                log_written: false,
                log_suppressed_reason: None,
                timestamp: now,
                enforcement: default_enforcement(),
            };
        }
    }

    for rule in &policy.blacklist_domains {
        if target_matches_domain(&normalized, rule) {
            return CheckResult {
                target: target.to_string(),
                normalized_target: normalized,
                verdict: Verdict::Block,
                action: if effective_dry_run {
                    "WOULD_BLOCK (dry-run)".to_string()
                } else {
                    "BLOCKED".to_string()
                },
                reason: format!("Ten mien gay xao nhang trong gio hoc ({rule})"),
                matched_rule: Some(rule.clone()),
                session_active: true,
                subject: status.subject,
                dry_run: effective_dry_run,
                log_written: false,
                log_suppressed_reason: None,
                timestamp: now,
                enforcement: default_enforcement(),
            };
        }
    }

    if policy.strict_mode {
        return CheckResult {
            target: target.to_string(),
            normalized_target: normalized,
            verdict: Verdict::Warn,
            action: if effective_dry_run {
                "WOULD_WARN (strict dry-run)".to_string()
            } else {
                "WARNED (strict)".to_string()
            },
            reason: "Che do nghiem ngat: muc tieu chua duoc khai bao trong whitelist".to_string(),
            matched_rule: None,
            session_active: true,
            subject: status.subject,
            dry_run: effective_dry_run,
            log_written: false,
            log_suppressed_reason: None,
            timestamp: now,
            enforcement: default_enforcement(),
        };
    }

    CheckResult {
        target: target.to_string(),
        normalized_target: normalized,
        verdict: Verdict::Allow,
        action: "ALLOWED (neutral)".to_string(),
        reason: "Muc tieu khong nam trong danh sach chan".to_string(),
        matched_rule: None,
        session_active: true,
        subject: status.subject,
        dry_run: effective_dry_run,
        log_written: false,
        log_suppressed_reason: None,
        timestamp: now,
        enforcement: default_enforcement(),
    }
}

fn should_suppress_for_cooldown(
    state_dir: &Path,
    normalized_target: &str,
    verdict: Verdict,
    cooldown_secs: i64,
    now: DateTime<Utc>,
) -> Result<bool, FocusError> {
    if cooldown_secs <= 0 {
        return Ok(false);
    }
    let recent = read_recent_events(state_dir, 40)?;
    for evt in recent.iter().rev() {
        if evt.event_type == "TARGET_CHECK"
            && evt.target.as_deref() == Some(normalized_target)
            && evt.verdict == Some(verdict)
        {
            let elapsed = (now - evt.timestamp).num_seconds();
            if (0..cooldown_secs).contains(&elapsed) {
                return Ok(true);
            }
            return Ok(false);
        }
    }
    Ok(false)
}

pub fn check_target_and_log(
    state_dir: &Path,
    policy: &FocusPolicy,
    target: &str,
    dry_run: bool,
    now: DateTime<Utc>,
) -> Result<CheckResult, FocusError> {
    check_target_and_log_opts(state_dir, policy, target, dry_run, false, now)
}

pub fn check_target_and_log_opts(
    state_dir: &Path,
    policy: &FocusPolicy,
    target: &str,
    dry_run: bool,
    force_blocks_only_log: bool,
    now: DateTime<Utc>,
) -> Result<CheckResult, FocusError> {
    let clean_target = target.trim();
    if clean_target.is_empty() {
        return Err(FocusError::InvalidInput(
            "Muc tieu can kiem tra khong duoc de trong.".to_string(),
        ));
    }

    let session = load_and_refresh_session(state_dir, now)?;
    let mut result = evaluate_target(clean_target, policy, session.as_ref(), dry_run, now);

    let effective_only_blocks = policy.log_only_blocked || force_blocks_only_log;
    if effective_only_blocks && result.verdict == Verdict::Allow {
        result.log_written = false;
        result.log_suppressed_reason =
            Some("Che do toi uu HDD: bo qua ghi log ALLOW".to_string());
        return Ok(result);
    }

    if should_suppress_for_cooldown(
        state_dir,
        &result.normalized_target,
        result.verdict,
        policy.log_cooldown_secs,
        now,
    )? {
        result.log_written = false;
        result.log_suppressed_reason = Some(format!(
            "Cooldown ghi dia {}s cho '{}' de bao ve HDD",
            policy.log_cooldown_secs, result.normalized_target
        ));
        return Ok(result);
    }

    append_event(
        state_dir,
        &FocusEvent {
            timestamp: now,
            event_type: "TARGET_CHECK".to_string(),
            subject: result.subject.clone(),
            target: Some(result.normalized_target.clone()),
            verdict: Some(result.verdict),
            action: result.action.clone(),
            reason: result.reason.clone(),
            dry_run: result.dry_run,
            enforcement: default_enforcement(),
        },
        policy.max_log_bytes,
    )?;
    result.log_written = true;
    Ok(result)
}

pub fn read_recent_events(state_dir: &Path, limit: usize) -> Result<Vec<FocusEvent>, FocusError> {
    let path = events_file_path(state_dir);
    if !path.exists() {
        return Ok(Vec::new());
    }
    let content = fs::read_to_string(path)?;
    let mut events = Vec::new();
    for line in content.lines() {
        let trimmed = line.trim();
        if trimmed.is_empty() {
            continue;
        }
        let evt: FocusEvent = serde_json::from_str(trimmed)?;
        events.push(evt);
    }
    if limit > 0 && events.len() > limit {
        let start = events.len() - limit;
        Ok(events.split_off(start))
    } else {
        Ok(events)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use chrono::TimeZone;
    use tempfile::TempDir;

    fn sample_time() -> DateTime<Utc> {
        Utc.with_ymd_and_hms(2026, 12, 7, 14, 0, 0).unwrap()
    }

    #[test]
    fn test_load_toml_and_json_policies() {
        let dir = TempDir::new().unwrap();
        let toml_path = dir.path().join("policy.toml");
        fs::write(
            &toml_path,
            r#"
policy_name = "Test TOML"
strict_mode = true
whitelist_domains = ["olm.vn"]
blacklist_domains = ["tiktok.com"]
"#,
        )
        .unwrap();
        let p_toml = load_policy(&toml_path).unwrap();
        assert_eq!(p_toml.policy_name, "Test TOML");
        assert!(p_toml.strict_mode);
        assert_eq!(p_toml.log_cooldown_secs, 30);
        assert_eq!(p_toml.max_log_bytes, 262_144);
        assert_eq!(p_toml.whitelist_domains, vec!["olm.vn"]);

        let json_path = dir.path().join("policy.json");
        fs::write(
            &json_path,
            r#"{
  "policy_name": "Test JSON",
  "strict_mode": false,
  "whitelist_processes": ["geogebra.exe"],
  "blacklist_processes": ["steam.exe"]
}"#,
        )
        .unwrap();
        let p_json = load_policy(&json_path).unwrap();
        assert_eq!(p_json.policy_name, "Test JSON");
        assert!(!p_json.strict_mode);
        assert_eq!(p_json.blacklist_processes, vec!["steam.exe"]);
    }

    #[test]
    fn test_normalize_target_urls_and_paths() {
        assert_eq!(
            normalize_target("https://www.TikTok.com:443/@hocsinh?lang=vi#top"),
            "www.tiktok.com"
        );
        assert_eq!(normalize_target("m.facebook.com."), "m.facebook.com");
        assert_eq!(
            normalize_target(r"C:\Riot Games\LeagueClient.exe"),
            "leagueclient.exe"
        );
        assert_eq!(normalize_target("/usr/bin/steam"), "steam");
    }

    #[test]
    fn test_domain_boundary_safety() {
        assert!(target_matches_domain("facebook.com", "facebook.com"));
        assert!(target_matches_domain("m.facebook.com", "facebook.com"));
        assert!(!target_matches_domain("notfacebook.com", "facebook.com"));
        assert!(!target_matches_domain("facebook.com.evil.org", "facebook.com"));
    }

    #[test]
    fn test_whitelist_overrides_blacklist() {
        let policy = default_policy();
        let now = sample_time();
        let session = SessionState {
            session_id: "s1".to_string(),
            subject: "Toan 12".to_string(),
            planned_minutes: 45,
            started_at: now,
            ends_at: now + Duration::minutes(45),
            active: true,
            dry_run: true,
            stopped_at: None,
            stop_reason: None,
            enforcement: default_enforcement(),
        };

        let edu_yt = evaluate_target(
            "https://edu.youtube.com/watch?v=abc",
            &policy,
            Some(&session),
            true,
            now + Duration::minutes(5),
        );
        assert_eq!(edu_yt.verdict, Verdict::Allow);

        let main_yt = evaluate_target(
            "https://www.youtube.com/shorts/123",
            &policy,
            Some(&session),
            true,
            now + Duration::minutes(5),
        );
        assert_eq!(main_yt.verdict, Verdict::Block);
    }

    #[test]
    fn test_remaining_time_and_expiration() {
        let now = sample_time();
        let session = SessionState {
            session_id: "s1".to_string(),
            subject: "Vat Ly".to_string(),
            planned_minutes: 45,
            started_at: now,
            ends_at: now + Duration::minutes(45),
            active: true,
            dry_run: false,
            stopped_at: None,
            stop_reason: None,
            enforcement: default_enforcement(),
        };

        let mid = compute_session_status(Some(&session), now + Duration::minutes(15));
        assert!(mid.active);
        assert!(!mid.expired);
        assert_eq!(mid.elapsed_seconds, 900);
        assert_eq!(mid.remaining_seconds, 1800);
        assert_eq!(mid.remaining_formatted, "30:00");
        assert_eq!(mid.progress_percent, 33.3);

        let end = compute_session_status(Some(&session), now + Duration::minutes(46));
        assert!(!end.active);
        assert!(end.expired);
        assert_eq!(end.remaining_seconds, 0);
        assert_eq!(end.progress_percent, 100.0);
    }

    #[test]
    fn test_inactive_session_allows_everything_and_strict_mode_warns() {
        let mut policy = default_policy();
        let now = sample_time();

        let no_session = evaluate_target("tiktok.com", &policy, None, false, now);
        assert_eq!(no_session.verdict, Verdict::Allow);
        assert!(!no_session.session_active);

        policy.strict_mode = true;
        let session = SessionState {
            session_id: "s1".to_string(),
            subject: "Hoa Hoc".to_string(),
            planned_minutes: 30,
            started_at: now,
            ends_at: now + Duration::minutes(30),
            active: true,
            dry_run: true,
            stopped_at: None,
            stop_reason: None,
            enforcement: default_enforcement(),
        };

        let unknown = evaluate_target("example-random-site.org", &policy, Some(&session), true, now);
        assert_eq!(unknown.verdict, Verdict::Warn);
        assert_eq!(unknown.action, "WOULD_WARN (strict dry-run)");
    }

    #[test]
    fn test_event_logging_roundtrip() {
        let temp = TempDir::new().unwrap();
        let policy = default_policy();
        let t0 = sample_time();

        start_session(temp.path(), "Tieng Anh", 45, true, t0).unwrap();
        let check1 = check_target_and_log(
            temp.path(),
            &policy,
            "tiktok.com",
            true,
            t0 + Duration::minutes(2),
        )
        .unwrap();
        assert_eq!(check1.verdict, Verdict::Block);
        assert!(check1.log_written);

        let check2 = check_target_and_log(
            temp.path(),
            &policy,
            "olm.vn",
            true,
            t0 + Duration::minutes(3),
        )
        .unwrap();
        assert_eq!(check2.verdict, Verdict::Allow);
        assert!(check2.log_written);

        stop_session(temp.path(), Some("Xong bai"), true, t0 + Duration::minutes(10)).unwrap();

        let events = read_recent_events(temp.path(), 10).unwrap();
        assert_eq!(events.len(), 4);
        assert_eq!(events[0].event_type, "SESSION_START");
        assert_eq!(events[1].verdict, Some(Verdict::Block));
        assert_eq!(events[2].verdict, Some(Verdict::Allow));
        assert_eq!(events[3].event_type, "SESSION_STOP");
    }

    #[test]
    fn test_hdd_log_cooldown_suppresses_duplicate_writes() {
        let temp = TempDir::new().unwrap();
        let mut policy = default_policy();
        policy.log_cooldown_secs = 30;
        let t0 = sample_time();

        start_session(temp.path(), "Toan", 45, true, t0).unwrap();
        let r1 = check_target_and_log(
            temp.path(),
            &policy,
            "tiktok.com",
            true,
            t0 + Duration::seconds(5),
        )
        .unwrap();
        assert!(r1.log_written);

        // Repeat same target 5s later (< 30s cooldown) -> suppressed!
        let r2 = check_target_and_log(
            temp.path(),
            &policy,
            "tiktok.com",
            true,
            t0 + Duration::seconds(10),
        )
        .unwrap();
        assert_eq!(r2.verdict, Verdict::Block);
        assert!(!r2.log_written);
        assert!(r2.log_suppressed_reason.is_some());

        // After cooldown (35s later) -> written again
        let r3 = check_target_and_log(
            temp.path(),
            &policy,
            "tiktok.com",
            true,
            t0 + Duration::seconds(40),
        )
        .unwrap();
        assert!(r3.log_written);

        let events = read_recent_events(temp.path(), 20).unwrap();
        assert_eq!(events.len(), 3); // SESSION_START + 2 checks (1 suppressed)
    }

    #[test]
    fn test_hdd_log_only_blocks_skips_allow() {
        let temp = TempDir::new().unwrap();
        let mut policy = default_policy();
        policy.log_only_blocked = true;
        let t0 = sample_time();

        start_session(temp.path(), "Vat Ly", 45, true, t0).unwrap();
        let allow_res = check_target_and_log(
            temp.path(),
            &policy,
            "olm.vn",
            true,
            t0 + Duration::seconds(10),
        )
        .unwrap();
        assert_eq!(allow_res.verdict, Verdict::Allow);
        assert!(!allow_res.log_written);

        let block_res = check_target_and_log(
            temp.path(),
            &policy,
            "tiktok.com",
            true,
            t0 + Duration::seconds(12),
        )
        .unwrap();
        assert_eq!(block_res.verdict, Verdict::Block);
        assert!(block_res.log_written);
    }

    #[test]
    fn test_hdd_log_rotation_caps_size() {
        let temp = TempDir::new().unwrap();
        let mut policy = default_policy();
        policy.log_cooldown_secs = 0;
        policy.max_log_bytes = 600;
        let t0 = sample_time();

        start_session(temp.path(), "Hoa", 45, true, t0).unwrap();
        for i in 0..15 {
            check_target_and_log(
                temp.path(),
                &policy,
                &format!("site-{i}.tiktok.com"),
                true,
                t0 + Duration::seconds(i + 1),
            )
            .unwrap();
        }

        let size = fs::metadata(events_file_path(temp.path())).unwrap().len() as usize;
        assert!(size <= 600, "events.jsonl size {size} exceeded cap 600");
        let events = read_recent_events(temp.path(), 20).unwrap();
        assert!(!events.is_empty());
    }
}
