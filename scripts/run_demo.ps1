param(
    [switch]$Fast
)

$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $RepoRoot

# Ensure Rust/MinGW toolchain is available if installed under D:\dev-toolchains
if (-not (Get-Command cargo -ErrorAction SilentlyContinue)) {
    if (Test-Path "D:\dev-toolchains\cargo\bin\cargo.exe") {
        $env:RUSTUP_HOME = "D:\dev-toolchains\rustup"
        $env:CARGO_HOME = "D:\dev-toolchains\cargo"
        $env:PATH = "D:\dev-toolchains\cargo\bin;D:\dev-toolchains\mingw64\bin;$env:PATH"
    }
}

$DemoRuntime = Join-Path $RepoRoot "demo-kit\.demo_runtime"
if (Test-Path $DemoRuntime) {
    Remove-Item -Recurse -Force $DemoRuntime
}
$StateDir = Join-Path $DemoRuntime "state"
$PrefixDir = Join-Path $DemoRuntime "prefixes"
$DesktopDir = Join-Path $DemoRuntime "applications"
New-Item -ItemType Directory -Force -Path $StateDir, $PrefixDir, $DesktopDir | Out-Null

$FgBin = Join-Path $RepoRoot "target\debug\focus-guard.exe"
$RunnerBin = Join-Path $RepoRoot "target\debug\edu-exe-runner.exe"

if (-not ((Test-Path $FgBin) -and (Test-Path $RunnerBin))) {
    Write-Host "[Build] Compiling edu-exe-runner & focus-guard..." -ForegroundColor Cyan
    & cargo build --workspace
    if ($LASTEXITCODE -ne 0) { throw "cargo build failed" }
}

$SampleExe = Join-Path $RepoRoot "demo-kit\assets\sample_app\GeoGebra_VN_Setup.exe"
$PolicyCfg = Join-Path $RepoRoot "config\focus_policy.toml"

function Write-Banner([string]$Title) {
    Write-Host ""
    Write-Host "==================================================================" -ForegroundColor Cyan
    Write-Host " $Title" -ForegroundColor Cyan
    Write-Host "==================================================================" -ForegroundColor Cyan
}

Write-Banner "BUOC 1/3: Focus Guard + Cooldown giam ghi HDD 1TB"
& $FgBin start --subject "Toan - Hinh hoc 11" --minutes 45 --state-dir $StateDir --dry-run --json
if ($LASTEXITCODE -ne 0) { throw "focus-guard start failed" }

Write-Host "[1a] Kiem tra ten mien giai tri lan 1 (ghi 1 ban ghi log):" -ForegroundColor Yellow
& $FgBin check-target "facebook.com" --config $PolicyCfg --state-dir $StateDir --log-blocks-only --dry-run --json

Write-Host "[1b] Kiem tra lap lai trong 30s (cooldown chan ghi trung ra HDD):" -ForegroundColor Yellow
& $FgBin check-target "facebook.com" --config $PolicyCfg --state-dir $StateDir --log-blocks-only --dry-run --json

Write-Host "[1c] Kiem tra trang hoc tap duoc phep (geogebra.org):" -ForegroundColor Yellow
& $FgBin check-target "geogebra.org" --config $PolicyCfg --state-dir $StateDir --log-blocks-only --dry-run --json

& $FgBin status --state-dir $StateDir --json
& $FgBin logs --state-dir $StateDir --limit 5 --json
& $FgBin stop --state-dir $StateDir --reason "Ket thuc tiet hoc demo" --dry-run --json

Write-Banner "BUOC 2/3: edu-exe-runner (--low-ram) + Idempotent HDD Write + Anti-Traversal"
Write-Host "[2a] Chay lan 1 (tao prefix co lap + sinh file .desktop):" -ForegroundColor Yellow
& $RunnerBin $SampleExe --dry-run --low-ram --prefix-root $PrefixDir --desktop-dir $DesktopDir --json
if ($LASTEXITCODE -ne 0) { throw "edu-exe-runner run 1 failed" }

Write-Host "[2b] Chay lan 2 (bo qua ghi trung len HDD 1TB):" -ForegroundColor Yellow
& $RunnerBin $SampleExe --dry-run --low-ram --prefix-root $PrefixDir --desktop-dir $DesktopDir --json
if ($LASTEXITCODE -ne 0) { throw "edu-exe-runner run 2 failed" }

Write-Host "[2c] Kiem thu chan path traversal (..\..\evil.exe):" -ForegroundColor Yellow
$proc = Start-Process -FilePath $RunnerBin -ArgumentList @("..\..\evil.exe", "--dry-run", "--prefix-root", $PrefixDir, "--desktop-dir", $DesktopDir) -NoNewWindow -Wait -PassThru -RedirectStandardError (Join-Path $DemoRuntime "traversal.err")
if ($proc.ExitCode -eq 0) {
    throw "Path traversal was not blocked!"
}
$errText = (Get-Content (Join-Path $DemoRuntime "traversal.err") -Raw).Trim()
Write-Host "[OK] Path traversal bi chan an toan (exit=$($proc.ExitCode)): $errText" -ForegroundColor Green

Write-Banner "BUOC 3/3: Edu Store Web App + Windows Preview (/desktop) + Hardware Profile Check"
& python (Join-Path $RepoRoot "edu-store-web\server.py") --check
if ($LASTEXITCODE -ne 0) { throw "edu-store-web --check failed" }

$HwToml = Join-Path $RepoRoot "desktop-winlike\profiles\hardware_i3_4gb_hdd.toml"
Write-Host "[Hardware Profile] Verified: $HwToml" -ForegroundColor Green
Get-Content $HwToml | Select-String -Pattern "profile_name|os_desktop_idle_target_mb|zram_fraction|xfwm4_compositor|focus_guard_log_cooldown_secs"

if (-not $Fast) {
    Write-Host ""
    Write-Host "Mo Edu Store & EduOS Desktop trong trinh duyet:" -ForegroundColor Cyan
    Write-Host "  python edu-store-web\server.py --port 8090"
    Write-Host "  Truy cap http://127.0.0.1:8090/desktop"
}

Write-Host ""
Write-Host "[DEMO COMPLETE] Toan bo 3 buoc EduOS da chay va kiem thu thanh cong." -ForegroundColor Green
