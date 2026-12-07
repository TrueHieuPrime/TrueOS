use chrono::Utc;
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use std::env;
use std::fmt;
use std::fs;
use std::io::Read;
use std::path::{Component, Path, PathBuf};
use std::process::Command;

#[derive(Debug, Clone)]
pub struct RunnerConfig {
    pub exe_path: PathBuf,
    pub prefix_root: PathBuf,
    pub desktop_dir: PathBuf,
    pub app_name_override: Option<String>,
    pub win_version: String,
    pub low_ram_mode: bool,
    pub dry_run: bool,
    pub create_desktop: bool,
    pub extra_args: Vec<String>,
    pub wine_bin_override: Option<PathBuf>,
}

#[derive(Debug)]
pub enum RunnerError {
    EmptyPath,
    InvalidCharacter,
    PathTraversal(String),
    NotAnExe(String),
    FileNotFound(PathBuf),
    NotAFile(PathBuf),
    InvalidSlug(String),
    InvalidWinVersion(String),
    Io(std::io::Error),
    WineExecutionFailed(String),
}

impl fmt::Display for RunnerError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            RunnerError::EmptyPath => write!(f, "Duong dan file .exe khong duoc de trong."),
            RunnerError::InvalidCharacter => {
                write!(f, "Duong dan chua ky tu dieu khien hoac ky tu NUL khong hop le.")
            }
            RunnerError::PathTraversal(p) => {
                write!(f, "Phat hien duong dan khong an toan (path traversal): {p}")
            }
            RunnerError::NotAnExe(p) => {
                write!(f, "Tep khong phai dinh dang .exe hop le: {p}")
            }
            RunnerError::FileNotFound(p) => {
                write!(f, "Khong tim thay tep .exe: {}", p.display())
            }
            RunnerError::NotAFile(p) => {
                write!(f, "Duong dan khong phai la tep thuong: {}", p.display())
            }
            RunnerError::InvalidSlug(s) => {
                write!(f, "Ten dinh danh (slug) khong hop le: {s}")
            }
            RunnerError::InvalidWinVersion(v) => {
                write!(
                    f,
                    "Phien ban Windows mo phong khong hop le '{v}' (chi ho tro: win10, win11, win7)."
                )
            }
            RunnerError::Io(err) => write!(f, "Loi nhap/xuat he thong: {err}"),
            RunnerError::WineExecutionFailed(msg) => write!(f, "Loi thuc thi Wine: {msg}"),
        }
    }
}

impl std::error::Error for RunnerError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            RunnerError::Io(err) => Some(err),
            _ => None,
        }
    }
}

impl From<std::io::Error> for RunnerError {
    fn from(value: std::io::Error) -> Self {
        RunnerError::Io(value)
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ExecutionMode {
    Live,
    DryRun,
    SimulatedNoWine,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct RunReport {
    pub app_name: String,
    pub app_slug: String,
    pub exe_path: PathBuf,
    pub has_mz_header: bool,
    pub win_version: String,
    pub low_ram_mode: bool,
    pub prefix_dir: PathBuf,
    pub prefix_metadata_written: bool,
    pub desktop_file: Option<PathBuf>,
    pub desktop_file_written: bool,
    pub wine_binary: Option<PathBuf>,
    pub wine_env: BTreeMap<String, String>,
    pub execution_mode: ExecutionMode,
    pub command_preview: String,
    pub warnings: Vec<String>,
    pub timestamp: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
struct PrefixMetadata {
    app_name: String,
    app_slug: String,
    exe_path: PathBuf,
    wine_arch: String,
    win_version: String,
    #[serde(default)]
    low_ram_mode: bool,
    locale: String,
    updated_at: String,
}

impl PrefixMetadata {
    fn matches_config(&self, other: &Self) -> bool {
        self.app_name == other.app_name
            && self.app_slug == other.app_slug
            && self.exe_path == other.exe_path
            && self.wine_arch == other.wine_arch
            && self.win_version == other.win_version
            && self.low_ram_mode == other.low_ram_mode
            && self.locale == other.locale
    }
}

fn home_dir() -> PathBuf {
    if let Ok(home) = env::var("HOME") {
        let trimmed = home.trim();
        if !trimmed.is_empty() {
            return PathBuf::from(trimmed);
        }
    }
    if let Ok(profile) = env::var("USERPROFILE") {
        let trimmed = profile.trim();
        if !trimmed.is_empty() {
            return PathBuf::from(trimmed);
        }
    }
    if let (Ok(drive), Ok(path)) = (env::var("HOMEDRIVE"), env::var("HOMEPATH")) {
        let combined = format!("{drive}{path}");
        if !combined.trim().is_empty() {
            return PathBuf::from(combined);
        }
    }
    PathBuf::from(".")
}

pub fn default_prefix_root() -> PathBuf {
    for key in ["EDUOS_PREFIX_ROOT", "TRUEEDU_PREFIX_ROOT"] {
        if let Ok(val) = env::var(key) {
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
        .join("prefixes")
}

pub fn default_desktop_dir() -> PathBuf {
    for key in ["EDUOS_DESKTOP_DIR", "TRUEEDU_DESKTOP_DIR"] {
        if let Ok(val) = env::var(key) {
            let trimmed = val.trim();
            if !trimmed.is_empty() {
                return PathBuf::from(trimmed);
            }
        }
    }
    home_dir()
        .join(".local")
        .join("share")
        .join("applications")
}

pub fn normalize_win_version(raw: &str) -> Result<String, RunnerError> {
    let trimmed = raw.trim().to_ascii_lowercase();
    if trimmed.is_empty() {
        return Ok("win10".to_string());
    }
    match trimmed.as_str() {
        "win10" | "win11" | "win7" => Ok(trimmed),
        _ => Err(RunnerError::InvalidWinVersion(raw.to_string())),
    }
}

pub fn clean_display_path(path: &Path) -> PathBuf {
    #[cfg(windows)]
    {
        let raw = path.to_string_lossy();
        if let Some(rest) = raw.strip_prefix(r"\\?\UNC\") {
            return PathBuf::from(format!(r"\\{rest}"));
        }
        if let Some(rest) = raw.strip_prefix(r"\\?\") {
            return PathBuf::from(rest);
        }
    }
    path.to_path_buf()
}

pub fn validate_exe_path(path: &Path) -> Result<PathBuf, RunnerError> {
    let raw = path.to_string_lossy();
    if raw.trim().is_empty() {
        return Err(RunnerError::EmptyPath);
    }
    if raw.chars().any(|c| c == '\0' || c.is_control()) {
        return Err(RunnerError::InvalidCharacter);
    }

    for comp in path.components() {
        if matches!(comp, Component::ParentDir) {
            return Err(RunnerError::PathTraversal(raw.into_owned()));
        }
    }
    if raw.split(['/', '\\']).any(|seg| seg == "..") {
        return Err(RunnerError::PathTraversal(raw.into_owned()));
    }

    let is_exe = path
        .extension()
        .and_then(|e| e.to_str())
        .map(|ext| ext.eq_ignore_ascii_case("exe"))
        .unwrap_or(false);
    if !is_exe {
        return Err(RunnerError::NotAnExe(raw.into_owned()));
    }

    if !path.exists() {
        return Err(RunnerError::FileNotFound(path.to_path_buf()));
    }
    if !path.is_file() {
        return Err(RunnerError::NotAFile(path.to_path_buf()));
    }

    let canonical = fs::canonicalize(path)?;
    Ok(clean_display_path(&canonical))
}

pub fn check_mz_header(path: &Path) -> bool {
    let mut file = match fs::File::open(path) {
        Ok(f) => f,
        Err(_) => return false,
    };
    let mut header = [0u8; 2];
    match file.read_exact(&mut header) {
        Ok(_) => &header == b"MZ",
        Err(_) => false,
    }
}

pub fn parse_app_name(exe_path: &Path) -> Result<String, RunnerError> {
    let stem = exe_path
        .file_stem()
        .and_then(|s| s.to_str())
        .ok_or_else(|| RunnerError::NotAnExe(exe_path.display().to_string()))?;

    let normalized = stem.replace(['_', '-'], " ");
    let cleaned: Vec<&str> = normalized.split_whitespace().collect();
    if cleaned.is_empty() {
        return Err(RunnerError::NotAnExe(exe_path.display().to_string()));
    }
    Ok(cleaned.join(" "))
}

pub fn transliterate_vietnamese(input: &str) -> String {
    let mut out = String::with_capacity(input.len());
    for ch in input.chars() {
        if ('\u{0300}'..='\u{036f}').contains(&ch) {
            continue;
        }
        let mapped = match ch {
            'á' | 'à' | 'ả' | 'ã' | 'ạ' | 'ă' | 'ắ' | 'ằ' | 'ẳ' | 'ẵ' | 'ặ' | 'â' | 'ấ'
            | 'ầ' | 'ẩ' | 'ẫ' | 'ậ' => 'a',
            'Á' | 'À' | 'Ả' | 'Ã' | 'Ạ' | 'Ă' | 'Ắ' | 'Ằ' | 'Ẳ' | 'Ẵ' | 'Ặ' | 'Â' | 'Ấ'
            | 'Ầ' | 'Ẩ' | 'Ẫ' | 'Ậ' => 'A',
            'é' | 'è' | 'ẻ' | 'ẽ' | 'ẹ' | 'ê' | 'ế' | 'ề' | 'ể' | 'ễ' | 'ệ' => 'e',
            'É' | 'È' | 'Ẻ' | 'Ẽ' | 'Ẹ' | 'Ê' | 'Ế' | 'Ề' | 'Ể' | 'Ễ' | 'Ệ' => 'E',
            'í' | 'ì' | 'ỉ' | 'ĩ' | 'ị' => 'i',
            'Í' | 'Ì' | 'Ỉ' | 'Ĩ' | 'Ị' => 'I',
            'ó' | 'ò' | 'ỏ' | 'õ' | 'ọ' | 'ô' | 'ố' | 'ồ' | 'ổ' | 'ỗ' | 'ộ' | 'ơ' | 'ớ'
            | 'ờ' | 'ở' | 'ỡ' | 'ợ' => 'o',
            'Ó' | 'Ò' | 'Ỏ' | 'Õ' | 'Ọ' | 'Ô' | 'Ố' | 'Ồ' | 'Ổ' | 'Ỗ' | 'Ộ' | 'Ơ' | 'Ớ'
            | 'Ờ' | 'Ở' | 'Ỡ' | 'Ợ' => 'O',
            'ú' | 'ù' | 'ủ' | 'ũ' | 'ụ' | 'ư' | 'ứ' | 'ừ' | 'ử' | 'ữ' | 'ự' => 'u',
            'Ú' | 'Ù' | 'Ủ' | 'Ũ' | 'Ụ' | 'Ư' | 'Ứ' | 'Ừ' | 'Ử' | 'Ữ' | 'Ự' => 'U',
            'ý' | 'ỳ' | 'ỷ' | 'ỹ' | 'ỵ' => 'y',
            'Ý' | 'Ỳ' | 'Ỷ' | 'Ỹ' | 'Ỵ' => 'Y',
            'đ' => 'd',
            'Đ' => 'D',
            other => other,
        };
        out.push(mapped);
    }
    out
}

pub fn slugify_app_name(name: &str) -> String {
    let ascii = transliterate_vietnamese(name);
    let mut slug = String::new();
    let mut prev_dash = false;

    for ch in ascii.chars() {
        if ch.is_ascii_alphanumeric() {
            slug.push(ch.to_ascii_lowercase());
            prev_dash = false;
        } else if !slug.is_empty() && !prev_dash {
            slug.push('-');
            prev_dash = true;
        }
    }

    while slug.ends_with('-') {
        slug.pop();
    }

    if slug.len() > 64 {
        slug.truncate(64);
        while slug.ends_with('-') {
            slug.pop();
        }
    }

    if slug.is_empty() {
        "eduos-app".to_string()
    } else {
        slug
    }
}

fn validate_slug(app_slug: &str) -> Result<(), RunnerError> {
    if app_slug.is_empty() || app_slug.len() > 64 || app_slug == "." || app_slug == ".." {
        return Err(RunnerError::InvalidSlug(app_slug.to_string()));
    }
    let mut chars = app_slug.chars();
    let Some(first) = chars.next() else {
        return Err(RunnerError::InvalidSlug(app_slug.to_string()));
    };
    if !first.is_ascii_lowercase() && !first.is_ascii_digit() {
        return Err(RunnerError::InvalidSlug(app_slug.to_string()));
    }
    if !chars.all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || c == '-') {
        return Err(RunnerError::InvalidSlug(app_slug.to_string()));
    }
    Ok(())
}

pub fn resolve_safe_prefix_dir(prefix_root: &Path, app_slug: &str) -> Result<PathBuf, RunnerError> {
    validate_slug(app_slug)?;
    let joined = prefix_root.join(app_slug);
    if !joined.starts_with(prefix_root) {
        return Err(RunnerError::PathTraversal(joined.display().to_string()));
    }
    if joined.file_name().and_then(|s| s.to_str()) != Some(app_slug) {
        return Err(RunnerError::InvalidSlug(app_slug.to_string()));
    }
    Ok(clean_display_path(&joined))
}

/// Ensures isolated prefix directory exists and avoids redundant HDD metadata rewrites
/// when configuration is unchanged (prevents tiny scattered I/O on 1TB HDD).
pub fn prepare_wine_prefix(
    prefix_dir: &Path,
    app_name: &str,
    app_slug: &str,
    exe_path: &Path,
    win_version: &str,
    low_ram_mode: bool,
) -> Result<(PathBuf, bool), RunnerError> {
    if !prefix_dir.exists() {
        fs::create_dir_all(prefix_dir)?;
    }

    let meta = PrefixMetadata {
        app_name: app_name.to_string(),
        app_slug: app_slug.to_string(),
        exe_path: clean_display_path(exe_path),
        wine_arch: "win64".to_string(),
        win_version: win_version.to_string(),
        low_ram_mode,
        locale: "vi_VN.UTF-8".to_string(),
        updated_at: Utc::now().to_rfc3339(),
    };
    let meta_path = prefix_dir.join("eduos-prefix.json");

    if meta_path.exists() {
        if let Ok(existing_raw) = fs::read_to_string(&meta_path) {
            if let Ok(existing) = serde_json::from_str::<PrefixMetadata>(&existing_raw) {
                if existing.matches_config(&meta) {
                    return Ok((meta_path, false));
                }
            }
        }
    }

    let json = serde_json::to_string_pretty(&meta)
        .map_err(|e| RunnerError::Io(std::io::Error::other(e)))?;
    fs::write(&meta_path, json)?;
    Ok((meta_path, true))
}

pub fn build_wine_env(
    prefix_dir: &Path,
    win_version: &str,
    low_ram_mode: bool,
) -> BTreeMap<String, String> {
    let mut env_map = BTreeMap::new();
    let clean_prefix = clean_display_path(prefix_dir);
    env_map.insert(
        "WINEPREFIX".to_string(),
        clean_prefix.to_string_lossy().into_owned(),
    );
    env_map.insert("WINEARCH".to_string(), "win64".to_string());
    env_map.insert("LANG".to_string(), "vi_VN.UTF-8".to_string());
    env_map.insert("LC_ALL".to_string(), "vi_VN.UTF-8".to_string());
    env_map.insert("LC_CTYPE".to_string(), "vi_VN.UTF-8".to_string());
    env_map.insert("WINEDEBUG".to_string(), "-all".to_string());
    env_map.insert("EDUOS_SANDBOX".to_string(), "1".to_string());
    env_map.insert("EDUOS_WIN_VERSION".to_string(), win_version.to_string());

    if low_ram_mode {
        // Prevent Wine / Mesa from generating thousands of tiny shader cache files on 1TB HDD
        // and prevent single Windows apps from exhausting 4GB DDR4 RAM.
        env_map.insert("MESA_GLSL_CACHE_DISABLE".to_string(), "1".to_string());
        env_map.insert("WINE_LARGE_ADDRESS_AWARE".to_string(), "0".to_string());
        env_map.insert("EDUOS_LOW_RAM".to_string(), "1".to_string());
        env_map.insert("EDUOS_HDD_OPTIMIZED".to_string(), "1".to_string());
    }

    env_map
}

pub fn detect_wine_binary(override_path: Option<&Path>) -> Option<PathBuf> {
    if let Some(p) = override_path {
        if p.exists() && p.is_file() {
            return Some(clean_display_path(p));
        }
    }
    for key in ["EDUOS_WINE_BIN", "TRUEEDU_WINE_BIN"] {
        if let Ok(env_bin) = env::var(key) {
            let trimmed = env_bin.trim();
            if !trimmed.is_empty() {
                let p = PathBuf::from(trimmed);
                if p.exists() && p.is_file() {
                    return Some(clean_display_path(&p));
                }
            }
        }
    }

    let path_os = env::var_os("PATH")?;
    let candidates: &[&str] = if cfg!(windows) {
        &["wine64.exe", "wine.exe", "wine64", "wine"]
    } else {
        &["wine64", "wine"]
    };

    for dir in env::split_paths(&path_os) {
        for cand in candidates {
            let full = dir.join(cand);
            if full.exists() && full.is_file() {
                return Some(clean_display_path(&full));
            }
        }
    }
    None
}

pub fn sanitize_desktop_value(value: &str) -> String {
    value
        .chars()
        .filter(|c| !c.is_control())
        .collect::<String>()
        .trim()
        .to_string()
}

pub fn escape_desktop_exec_arg(arg: &str) -> String {
    let safe = sanitize_desktop_value(arg);
    let mut escaped = String::with_capacity(safe.len() + 4);
    escaped.push('"');
    for ch in safe.chars() {
        match ch {
            '"' | '\\' | '`' | '$' => {
                escaped.push('\\');
                escaped.push(ch);
            }
            other => escaped.push(other),
        }
    }
    escaped.push('"');
    escaped
}

pub fn generate_desktop_entry(
    app_name: &str,
    app_slug: &str,
    exe_path: &Path,
    prefix_dir: &Path,
    win_version: &str,
) -> String {
    let safe_name = sanitize_desktop_value(app_name);
    let safe_slug = sanitize_desktop_value(app_slug);
    let safe_prefix = sanitize_desktop_value(&clean_display_path(prefix_dir).to_string_lossy());
    let safe_win = sanitize_desktop_value(win_version);
    let quoted_exe = escape_desktop_exec_arg(&clean_display_path(exe_path).to_string_lossy());

    [
        "[Desktop Entry]".to_string(),
        "Version=1.0".to_string(),
        "Type=Application".to_string(),
        format!("Name={safe_name}"),
        format!("Comment=Mo ung dung Windows trong sandbox EduOS ({safe_slug})"),
        format!("Exec=edu-exe-runner {quoted_exe}"),
        "Terminal=false".to_string(),
        "Categories=Education;Utility;".to_string(),
        "StartupNotify=true".to_string(),
        format!("X-EduOS-AppSlug={safe_slug}"),
        format!("X-EduOS-Prefix={safe_prefix}"),
        "X-EduOS-Locale=vi_VN.UTF-8".to_string(),
        format!("X-EduOS-WinVersion={safe_win}"),
        String::new(),
    ]
    .join("\n")
}

/// Writes `.desktop` shortcut only if content has changed, avoiding redundant HDD writes.
pub fn write_desktop_shortcut(
    desktop_dir: &Path,
    app_slug: &str,
    content: &str,
) -> Result<(PathBuf, bool), RunnerError> {
    validate_slug(app_slug)?;
    if !desktop_dir.exists() {
        fs::create_dir_all(desktop_dir)?;
    }
    let file_path = desktop_dir.join(format!("eduos-{app_slug}.desktop"));

    if file_path.exists() {
        if let Ok(existing) = fs::read_to_string(&file_path) {
            if existing == content {
                return Ok((clean_display_path(&file_path), false));
            }
        }
    }

    fs::write(&file_path, content)?;

    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        let perms = fs::Permissions::from_mode(0o755);
        fs::set_permissions(&file_path, perms)?;
    }

    Ok((clean_display_path(&file_path), true))
}

fn format_command_preview(
    wine_binary: Option<&Path>,
    wine_env: &BTreeMap<String, String>,
    exe_path: &Path,
    extra_args: &[String],
) -> String {
    let bin = wine_binary
        .map(|p| p.display().to_string())
        .unwrap_or_else(|| "wine64".to_string());
    let prefix = wine_env
        .get("WINEPREFIX")
        .map(String::as_str)
        .unwrap_or("");
    let lang = wine_env
        .get("LANG")
        .map(String::as_str)
        .unwrap_or("vi_VN.UTF-8");
    let lc_all = wine_env
        .get("LC_ALL")
        .map(String::as_str)
        .unwrap_or("vi_VN.UTF-8");

    let mut parts = vec![
        format!("WINEPREFIX=\"{prefix}\""),
        format!("LANG={lang}"),
        format!("LC_ALL={lc_all}"),
        bin,
        format!("\"{}\"", exe_path.display()),
    ];
    for arg in extra_args {
        parts.push(format!("\"{arg}\""));
    }
    parts.join(" ")
}

pub fn run(config: &RunnerConfig) -> Result<RunReport, RunnerError> {
    let canonical_exe = validate_exe_path(&config.exe_path)?;
    let win_version = normalize_win_version(&config.win_version)?;
    let mut warnings = Vec::new();

    let has_mz_header = check_mz_header(&canonical_exe);
    if !has_mz_header {
        warnings.push(
            "Tep .exe khong co chu ky MZ hop le; dang tiep tuc o che do tuong thich thu nghiem."
                .to_string(),
        );
    }

    let app_name = match config
        .app_name_override
        .as_deref()
        .map(str::trim)
        .filter(|s| !s.is_empty())
    {
        Some(custom) => custom.to_string(),
        None => parse_app_name(&canonical_exe)?,
    };

    let app_slug = slugify_app_name(&app_name);
    let prefix_dir = resolve_safe_prefix_dir(&config.prefix_root, &app_slug)?;
    let (_, prefix_metadata_written) = prepare_wine_prefix(
        &prefix_dir,
        &app_name,
        &app_slug,
        &canonical_exe,
        &win_version,
        config.low_ram_mode,
    )?;

    let wine_env = build_wine_env(&prefix_dir, &win_version, config.low_ram_mode);

    let (desktop_file, desktop_file_written) = if config.create_desktop {
        let entry = generate_desktop_entry(
            &app_name,
            &app_slug,
            &canonical_exe,
            &prefix_dir,
            &win_version,
        );
        let (path, written) = write_desktop_shortcut(&config.desktop_dir, &app_slug, &entry)?;
        (Some(path), written)
    } else {
        (None, false)
    };

    let wine_binary = detect_wine_binary(config.wine_bin_override.as_deref());
    let command_preview = format_command_preview(
        wine_binary.as_deref(),
        &wine_env,
        &canonical_exe,
        &config.extra_args,
    );

    let execution_mode = if config.dry_run {
        ExecutionMode::DryRun
    } else if let Some(ref wine_bin) = wine_binary {
        let status = Command::new(wine_bin)
            .arg(&canonical_exe)
            .args(&config.extra_args)
            .envs(&wine_env)
            .status()
            .map_err(|e| RunnerError::WineExecutionFailed(e.to_string()))?;
        if !status.success() {
            return Err(RunnerError::WineExecutionFailed(format!(
                "Tien trinh Wine thoat voi ma: {:?}",
                status.code()
            )));
        }
        ExecutionMode::Live
    } else {
        warnings.push(
            "Khong tim thay Wine tren he thong; da kich hoat che do mo phong an toan (SimulatedNoWine)."
                .to_string(),
        );
        ExecutionMode::SimulatedNoWine
    };

    Ok(RunReport {
        app_name,
        app_slug,
        exe_path: canonical_exe,
        has_mz_header,
        win_version,
        low_ram_mode: config.low_ram_mode,
        prefix_dir,
        prefix_metadata_written,
        desktop_file,
        desktop_file_written,
        wine_binary,
        wine_env,
        execution_mode,
        command_preview,
        warnings,
        timestamp: Utc::now().to_rfc3339(),
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::TempDir;

    #[test]
    fn test_slugify_ascii_and_vietnamese() {
        assert_eq!(
            slugify_app_name("Ôn Thi Toán 12_Setup"),
            "on-thi-toan-12-setup"
        );
        assert_eq!(slugify_app_name("Đề Kiểm Tra Lý 10"), "de-kiem-tra-ly-10");
        assert_eq!(slugify_app_name("GeoGebra-Classic_6"), "geogebra-classic-6");
        assert_eq!(slugify_app_name("!!!@@@###"), "eduos-app");
    }

    #[test]
    fn test_parse_app_name() {
        let name = parse_app_name(Path::new("/tmp/GeoGebra_VN-Setup.exe")).unwrap();
        assert_eq!(name, "GeoGebra VN Setup");
    }

    #[test]
    fn test_validate_exe_path_rejects_traversal_and_invalid_inputs() {
        assert!(matches!(
            validate_exe_path(Path::new("")),
            Err(RunnerError::EmptyPath)
        ));
        assert!(matches!(
            validate_exe_path(Path::new("foo\0bar.exe")),
            Err(RunnerError::InvalidCharacter)
        ));
        assert!(matches!(
            validate_exe_path(Path::new("../evil.exe")),
            Err(RunnerError::PathTraversal(_))
        ));
        assert!(matches!(
            validate_exe_path(Path::new("sub/../../evil.exe")),
            Err(RunnerError::PathTraversal(_))
        ));
        assert!(matches!(
            validate_exe_path(Path::new(r"sub\..\evil.exe")),
            Err(RunnerError::PathTraversal(_))
        ));
        assert!(matches!(
            validate_exe_path(Path::new("notes.txt")),
            Err(RunnerError::NotAnExe(_))
        ));
    }

    #[test]
    fn test_validate_exe_path_accepts_real_temp_exe_and_checks_mz() {
        let dir = TempDir::new().unwrap();
        let exe = dir.path().join("Sample_App.exe");
        fs::write(&exe, b"MZ\x90\x00EduOS test").unwrap();

        let validated = validate_exe_path(&exe).unwrap();
        assert!(validated.ends_with("Sample_App.exe"));
        assert!(check_mz_header(&validated));

        let bad_mz = dir.path().join("NoMz.exe");
        fs::write(&bad_mz, b"NOT_MZ").unwrap();
        assert!(!check_mz_header(&bad_mz));
    }

    #[test]
    fn test_resolve_safe_prefix_dir_containment() {
        let root = PathBuf::from("/tmp/eduos/prefixes");
        let resolved = resolve_safe_prefix_dir(&root, "geogebra-vn").unwrap();
        assert!(resolved.starts_with(&root));
        assert_eq!(resolved, root.join("geogebra-vn"));

        assert!(matches!(
            resolve_safe_prefix_dir(&root, ".."),
            Err(RunnerError::InvalidSlug(_))
        ));
        assert!(matches!(
            resolve_safe_prefix_dir(&root, "../escape"),
            Err(RunnerError::InvalidSlug(_))
        ));
        assert!(matches!(
            resolve_safe_prefix_dir(&root, "Bad_Slug"),
            Err(RunnerError::InvalidSlug(_))
        ));
    }

    #[test]
    fn test_low_ram_hdd_wine_env_flags() {
        let prefix = Path::new("/home/student/.local/share/eduos/prefixes/geogebra");
        let env_low = build_wine_env(prefix, "win10", true);
        assert_eq!(env_low.get("LANG").map(String::as_str), Some("vi_VN.UTF-8"));
        assert_eq!(
            env_low.get("LC_ALL").map(String::as_str),
            Some("vi_VN.UTF-8")
        );
        assert_eq!(env_low.get("WINEDEBUG").map(String::as_str), Some("-all"));
        assert_eq!(
            env_low.get("MESA_GLSL_CACHE_DISABLE").map(String::as_str),
            Some("1")
        );
        assert_eq!(
            env_low.get("WINE_LARGE_ADDRESS_AWARE").map(String::as_str),
            Some("0")
        );
        assert_eq!(env_low.get("EDUOS_LOW_RAM").map(String::as_str), Some("1"));
        assert_eq!(
            env_low.get("EDUOS_HDD_OPTIMIZED").map(String::as_str),
            Some("1")
        );

        let env_std = build_wine_env(prefix, "win11", false);
        assert!(!env_std.contains_key("MESA_GLSL_CACHE_DISABLE"));
        assert_eq!(
            env_std.get("EDUOS_WIN_VERSION").map(String::as_str),
            Some("win11")
        );
    }

    #[test]
    fn test_desktop_entry_generation_and_sanitization() {
        let entry = generate_desktop_entry(
            "App\nExec=evil\r\n",
            "app-test",
            Path::new(r#"C:\Apps\My "Special" $App.exe"#),
            Path::new("/tmp/prefix/app-test"),
            "win10",
        );

        assert!(entry.contains("[Desktop Entry]"));
        assert!(entry.contains("Terminal=false"));
        assert!(entry.contains("Name=AppExec=evil\n"));
        assert!(!entry.contains("\nExec=evil"));
        assert!(entry.contains(r#"Exec=edu-exe-runner "C:\\Apps\\My \"Special\" \$App.exe""#));
        assert!(entry.contains("X-EduOS-Locale=vi_VN.UTF-8"));
        assert!(entry.contains("X-EduOS-WinVersion=win10"));
    }

    #[test]
    fn test_hdd_idempotent_prefix_and_desktop_skip_redundant_writes() {
        let temp = TempDir::new().unwrap();
        let exe = temp.path().join("GeoGebra_Toán_12.exe");
        fs::write(&exe, b"MZ\x90\x00dummy").unwrap();

        let cfg = RunnerConfig {
            exe_path: exe,
            prefix_root: temp.path().join("prefixes"),
            desktop_dir: temp.path().join("applications"),
            app_name_override: None,
            win_version: "win10".to_string(),
            low_ram_mode: true,
            dry_run: true,
            create_desktop: true,
            extra_args: vec![],
            wine_bin_override: None,
        };

        let first = run(&cfg).unwrap();
        assert!(first.prefix_metadata_written);
        assert!(first.desktop_file_written);
        assert!(first.prefix_dir.join("eduos-prefix.json").exists());
        assert!(first.desktop_file.as_ref().unwrap().exists());

        // Second identical launch skips redundant HDD writes!
        let second = run(&cfg).unwrap();
        assert!(!second.prefix_metadata_written);
        assert!(!second.desktop_file_written);
    }
}
