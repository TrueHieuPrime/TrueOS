param(
    [string]$IsoPath = 'D:\TrueEdu-ISO\TrueOS-v1.0-amd64.iso',
    [int]$VncPort = 5900,
    [int]$WebPort = 6080,
    [int]$RamMB = 4096,
    [int]$Cpus = 2,
    [string]$VgaType = 'vmware'
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$QemuExe = 'D:\dev-toolchains\qemu\qemu-system-x86_64.exe'
$NoVncDir = 'D:\dev-toolchains\noVNC\noVNC-1.5.0'

if (-not (Test-Path $QemuExe)) { throw "Khong tim thay QEMU tai: $QemuExe" }
if (-not (Test-Path $NoVncDir)) { throw "Khong tim thay noVNC tai: $NoVncDir" }
if (-not (Test-Path $IsoPath)) { throw "Khong tim thay ISO tai: $IsoPath" }

$ResolvedIso = (Resolve-Path $IsoPath).Path
$QemuRoot = Split-Path -Parent $QemuExe
$BiosFile = Get-ChildItem $QemuRoot -Recurse -Filter 'bios-256k.bin' -ErrorAction SilentlyContinue | Select-Object -First 1
$BiosDir = if ($BiosFile) { $BiosFile.DirectoryName } else { $QemuRoot }
$VncDisplay = $VncPort - 5900
if ($VncDisplay -lt 0) { throw "VncPort phai >= 5900 (hien tai: $VncPort)" }

function Build-QemuArgs {
    param([string]$AccelArg)
    return @(
        '-L', $BiosDir,
        '-accel', $AccelArg,
        '-m', "$RamMB",
        '-smp', "$Cpus",
        '-cdrom', $ResolvedIso,
        '-boot', 'd',
        '-vga', $VgaType,
        '-usb',
        '-device', 'usb-tablet',
        '-device', 'virtio-net-pci,netdev=net0',
        '-netdev', 'user,id=net0,hostfwd=tcp:127.0.0.1:8091-:8090',
        '-vnc', "127.0.0.1:$VncDisplay"
    )
}

$logDir = Join-Path $env:TEMP 'trueos-novnc'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$errLog = Join-Path $logDir 'qemu-stderr.log'
$outLog = Join-Path $logDir 'qemu-stdout.log'

[Console]::WriteLine('=== TrueOS (Powered by Deepin) QEMU + noVNC Launcher ===')
[Console]::WriteLine("ISO      : $ResolvedIso")
[Console]::WriteLine("VGA      : $VgaType (KMS + Xorg 2D safe)")
[Console]::WriteLine("BIOS Dir : $BiosDir")
[Console]::WriteLine('Thu khoi dong QEMU voi WHPX (tang toc phan cung)...')

$qemuProc = Start-Process -FilePath $QemuExe -ArgumentList (Build-QemuArgs 'whpx,kernel-irqchip=off') `
    -PassThru -NoNewWindow -RedirectStandardError $errLog -RedirectStandardOutput $outLog
Start-Sleep -Milliseconds 1800

$chosenAccel = 'whpx,kernel-irqchip=off'
if ($qemuProc.HasExited) {
    $whpxErr = if (Test-Path $errLog) { (Get-Content $errLog -Raw).Trim() } else { '' }
    [Console]::WriteLine("WHPX khong kha dung ($whpxErr). Chuyen sang TCG multi-thread...")
    $chosenAccel = 'tcg,thread=multi'
    $qemuProc = Start-Process -FilePath $QemuExe -ArgumentList (Build-QemuArgs $chosenAccel) `
        -PassThru -NoNewWindow -RedirectStandardError $errLog -RedirectStandardOutput $outLog
    Start-Sleep -Milliseconds 1500
    if ($qemuProc.HasExited) {
        $tcgErr = if (Test-Path $errLog) { (Get-Content $errLog -Raw).Trim() } else { '' }
        throw "QEMU khong the khoi dong voi ca WHPX va TCG: $tcgErr"
    }
}

[Console]::WriteLine("QEMU dang chay (PID=$($qemuProc.Id), accel=$chosenAccel, VNC=127.0.0.1:$VncPort)")
[Console]::WriteLine("Mo noVNC tai: http://127.0.0.1:$WebPort/vnc.html?autoconnect=true&resize=scale")
[Console]::WriteLine("TrueOS Store (sau khi boot xong): http://127.0.0.1:8091/")
[Console]::WriteLine('Nhan Ctrl+C de dung ca websockify va QEMU.')

try {
    & python -m websockify --web $NoVncDir "127.0.0.1:$WebPort" "127.0.0.1:$VncPort"
} finally {
    if ($qemuProc -and -not $qemuProc.HasExited) {
        [Console]::WriteLine("Dang tat QEMU (PID=$($qemuProc.Id))...")
        Stop-Process -Id $qemuProc.Id -Force -ErrorAction SilentlyContinue
    }
}
