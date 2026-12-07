param(
    [switch]$Fast,
    [int]$Delay = 1
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = 'utf-8'

if (Test-Path 'D:\dev-toolchains\cargo\bin') {
    $env:RUSTUP_HOME = 'D:\dev-toolchains\rustup'
    $env:CARGO_HOME = 'D:\dev-toolchains\cargo'
    $env:PATH = "D:\dev-toolchains\cargo\bin;D:\dev-toolchains\mingw64\bin;$env:PATH"
}

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = (Resolve-Path (Join-Path $ScriptDir '..\..')).Path
$RuntimeDir = Join-Path $RepoRoot 'demo-kit\.demo_runtime'
$StateDir = Join-Path $RuntimeDir 'focus_state'
$PrefixRoot = Join-Path $RuntimeDir 'prefixes'
$DesktopDir = Join-Path $RuntimeDir 'applications'
$PolicyFile = Join-Path $RepoRoot 'config\focus_policy.toml'
$SampleExe = Join-Path $RepoRoot 'demo-kit\assets\sample_app\GeoGebra_VN_Setup.exe'
$AssistantPy = Join-Path $RepoRoot 'demo-kit\scripts\trueedu_assistant.py'
$SummaryJson = Join-Path $RepoRoot 'ai-kaggle\artifacts\benchmark_summary.json'

function Find-TrueEduBinary {
    param([string]$Name)
    foreach ($candidate in @(
        (Join-Path $RepoRoot "target\release\$Name.exe"),
        (Join-Path $RepoRoot "target\debug\$Name.exe"),
        (Join-Path $RepoRoot "target\release\$Name"),
        (Join-Path $RepoRoot "target\debug\$Name")
    )) {
        if (Test-Path $candidate) { return $candidate }
    }
    return $null
}

function Step-Pause {
    if (-not $Fast -and $Delay -gt 0) {
        Start-Sleep -Seconds $Delay
    }
}

$FocusBin = Find-TrueEduBinary 'trueedu-focus-guard'
$RunnerBin = Find-TrueEduBinary 'trueedu-exe-runner'

if (-not $FocusBin -or -not $RunnerBin) {
    [Console]::WriteLine('[TrueEdu] Chua co binary Rust, dang bien dich bang cargo build --workspace ...')
    Push-Location $RepoRoot
    & cargo build --workspace
    $buildCode = $LASTEXITCODE
    Pop-Location
    if ($buildCode -ne 0) { throw "cargo build failed with code $buildCode" }
    $FocusBin = Find-TrueEduBinary 'trueedu-focus-guard'
    $RunnerBin = Find-TrueEduBinary 'trueedu-exe-runner'
}

if (-not (Test-Path $SampleExe)) {
    [Console]::WriteLine("[TrueEdu] Tao file .exe mau an toan tai $SampleExe ...")
    $parentDir = Split-Path -Parent $SampleExe
    New-Item -ItemType Directory -Force -Path $parentDir | Out-Null
    $bytes = New-Object byte[] 128
    $hdr = [System.Text.Encoding]::ASCII.GetBytes("MZ`0TrueEdu Harmless Test Fixture (Not Executable Code)`r`n")
    $hdr[2] = 0x90
    $hdr[3] = 0x00
    [Array]::Copy($hdr, $bytes, [Math]::Min($hdr.Length, 128))
    [System.IO.File]::WriteAllBytes($SampleExe, $bytes)
}

if (Test-Path $RuntimeDir) { Remove-Item -Recurse -Force $RuntimeDir }
New-Item -ItemType Directory -Force -Path $StateDir, $PrefixRoot, $DesktopDir | Out-Null

[Console]::WriteLine('========================================================================')
[Console]::WriteLine('  TRUEEDU OS PROTOTYPE DEMO (ZERO-TERMINAL) - THPT XUAN PHUONG')
[Console]::WriteLine('========================================================================')
[Console]::WriteLine("Sandbox Runtime : $RuntimeDir")
[Console]::WriteLine("Focus Guard Bin : $FocusBin")
[Console]::WriteLine("Exe Runner Bin  : $RunnerBin")
[Console]::WriteLine("TrueEdu Hub Web : python web-portal\trueedu_hub.py --open")
[Console]::WriteLine('')

[Console]::WriteLine('------------------------------------------------------------------------')
[Console]::WriteLine('BUOC 1: BAT PHIEN HOC TAP & CHONG XAO NHANG (trueedu-focus-guard)')
[Console]::WriteLine('------------------------------------------------------------------------')
& $FocusBin start --subject "Toán 12" --minutes 45 --state-dir $StateDir --dry-run
if ($LASTEXITCODE -ne 0) { throw 'trueedu-focus-guard start failed' }
[Console]::WriteLine('')
& $FocusBin status --state-dir $StateDir
[Console]::WriteLine('')
[Console]::WriteLine('[Kiem tra cac muc tieu trong gio hoc]')
foreach ($target in @('tiktok.com', 'LeagueClient.exe', 'facebook.com', 'olm.vn', 'GeoGebra.exe')) {
    & $FocusBin check-target $target --config $PolicyFile --state-dir $StateDir --dry-run
    if ($LASTEXITCODE -ne 0) { throw "trueedu-focus-guard check-target failed for $target" }
}
[Console]::WriteLine('')
& $FocusBin logs --state-dir $StateDir --limit 10
Step-Pause

[Console]::WriteLine('')
[Console]::WriteLine('------------------------------------------------------------------------')
[Console]::WriteLine('BUOC 2: CHAY FILE .EXE TRONG SANDBOX & SINH SHORTCUT (trueedu-exe-runner)')
[Console]::WriteLine('------------------------------------------------------------------------')
& $RunnerBin $SampleExe --dry-run --win-version win10 --prefix-root $PrefixRoot --desktop-dir $DesktopDir
if ($LASTEXITCODE -ne 0) { throw 'trueedu-exe-runner failed' }

$desktopFile = Join-Path $DesktopDir 'trueedu-geogebra-vn-setup.desktop'
[Console]::WriteLine('')
[Console]::WriteLine("[Noi dung file .desktop shortcut da sinh: $desktopFile]")
Get-Content -Encoding UTF8 $desktopFile | ForEach-Object { [Console]::WriteLine("  $_") }

[Console]::WriteLine('')
[Console]::WriteLine('[Kiem thu bao mat chong Path Traversal: ../malicious.exe]')
$prevErrPref = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
$traversalOut = & $RunnerBin '../malicious.exe' --dry-run --prefix-root $PrefixRoot --desktop-dir $DesktopDir 2>&1
$traversalCode = $LASTEXITCODE
$ErrorActionPreference = $prevErrPref
$traversalOut | ForEach-Object { [Console]::WriteLine("  $_") }
if ($traversalCode -eq 0) {
    throw 'Path traversal check failed: ../malicious.exe was not rejected!'
}
[Console]::WriteLine("[OK] He thong da tu choi duong dan khong an toan (exit code = $traversalCode).")
Step-Pause

[Console]::WriteLine('')
[Console]::WriteLine('------------------------------------------------------------------------')
[Console]::WriteLine('BUOC 3: TRO LY AI TIENG VIET & SO LIEU BENCHMARK KAGGLE/EDGE')
[Console]::WriteLine('------------------------------------------------------------------------')
& python $AssistantPy --demo --runtime-dir $RuntimeDir --summary-path $SummaryJson
if ($LASTEXITCODE -ne 0) { throw 'trueedu_assistant.py --demo failed' }

[Console]::WriteLine('')
[Console]::WriteLine('------------------------------------------------------------------------')
[Console]::WriteLine('DON DEP PHIEN DEMO')
[Console]::WriteLine('------------------------------------------------------------------------')
& $FocusBin stop --state-dir $StateDir --reason 'Hoan thanh video demo TrueEdu' --dry-run
if ($LASTEXITCODE -ne 0) { throw 'trueedu-focus-guard stop failed' }
[Console]::WriteLine('')
[Console]::WriteLine('[HOAN TAT] Demo 3 buoc TrueEdu OS da chay thanh cong!')
