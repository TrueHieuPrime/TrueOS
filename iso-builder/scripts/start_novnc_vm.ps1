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
$StoreHostPort = 8091
$StoreGuestPort = 8090

if (-not (Test-Path $QemuExe)) { throw "Khong tim thay QEMU tai: $QemuExe" }
if (-not (Test-Path $NoVncDir)) { throw "Khong tim thay noVNC tai: $NoVncDir" }
if (-not (Test-Path $IsoPath)) {
    $isoHint = ''
    $isoDir = Split-Path -Parent $IsoPath
    if ($isoDir -and (Test-Path $isoDir)) {
        $available = @(Get-ChildItem -Path $isoDir -Filter '*.iso' -File -ErrorAction SilentlyContinue |
            Select-Object -ExpandProperty Name)
        if ($available.Count -gt 0) { $isoHint = " ISO hien co trong thu muc: $($available -join ', ')." }
    }
    throw "Khong tim thay ISO tai: $IsoPath.$isoHint"
}

$ResolvedIso = (Resolve-Path $IsoPath).Path
$QemuRoot = Split-Path -Parent $QemuExe

# --- Helper functions -------------------------------------------------------

function Test-FirmwareDir {
    param([string]$Dir, [string]$Bios, [string]$VgaRom)

    if (-not $Dir) { return $false }
    if (-not (Test-Path (Join-Path $Dir $Bios))) { return $false }
    if (-not (Test-Path (Join-Path $Dir $VgaRom))) { return $false }
    return $true
}

# Tim thu muc firmware day du (bios-256k.bin + vgabios-<vga>.bin).
# Tra ve $null khi khong chac chan -> goi y bo -L de QEMU tu tim data dir.
function Resolve-QemuFirmwareDir {
    param([string]$Root, [string]$Vga)

    $bios = 'bios-256k.bin'
    $vgaRom = "vgabios-$Vga.bin"

    # Uu tien <qemu-root>\share (day la data dir chuan cua ban QEMU Windows).
    $shareDir = Join-Path $Root 'share'
    if (Test-FirmwareDir -Dir $shareDir -Bios $bios -VgaRom $vgaRom) { return $shareDir }

    # Du phong: chi nhan thu muc co du ca BIOS lan VGA ROM di kem.
    $biosHit = Get-ChildItem -Path $Root -Recurse -Filter $bios -File -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($biosHit -and (Test-FirmwareDir -Dir $biosHit.DirectoryName -Bios $bios -VgaRom $vgaRom)) {
        return $biosHit.DirectoryName
    }

    return $null
}

# Kiem tra port dang LISTENING (dung netstat, khong can quyen admin).
function Test-PortInUse {
    param([int]$Port)

    $pattern = '^\s*TCP\s+\S+:' + $Port + '\s+\S+\s+LISTENING'
    $savedPreference = $ErrorActionPreference
    $lines = @()
    try {
        # Ha muc do loi de stderr cua netstat khong bien thanh exception.
        $ErrorActionPreference = 'Continue'
        $lines = & netstat -ano -p tcp 2>$null
    } catch {
        return $false
    } finally {
        $ErrorActionPreference = $savedPreference
    }

    foreach ($line in @($lines)) {
        if ($line -match $pattern) { return $true }
    }
    return $false
}

# Doc log an toan (file rong/khong ton tai -> chuoi rong, khong nem loi).
function Get-LogText {
    param([string]$Path)

    if (-not (Test-Path $Path)) { return '' }
    $raw = Get-Content -Path $Path -Raw -ErrorAction SilentlyContinue
    if ([string]::IsNullOrWhiteSpace($raw)) { return '' }
    return $raw.Trim()
}

function Get-LogTail {
    param([string]$Path, [int]$Lines = 8)

    $text = Get-LogText -Path $Path
    if (-not $text) { return '(khong co thong bao loi)' }
    $all = $text -split "`r?`n"
    return (($all | Select-Object -Last $Lines) -join ' | ')
}

function Quote-Arg {
    param([string]$Value)

    return '"' + $Value + '"'
}

function Build-QemuArgs {
    param([string]$AccelArg)

    $list = New-Object System.Collections.Generic.List[string]

    # -L chi duoc them khi chac chan thu muc firmware day du; neu bo trong,
    # QEMU 11 tren Windows tu tim data dir canh file exe.
    if ($FirmwareDir) {
        $list.Add('-L')
        $list.Add((Quote-Arg $FirmwareDir))
    }

    foreach ($item in @(
            '-accel', $AccelArg,
            '-m', "$RamMB",
            '-smp', "$Cpus",
            '-cdrom', (Quote-Arg $ResolvedIso),
            '-boot', 'd',
            '-rtc', 'base=localtime,clock=host',
            '-vga', $VgaType,
            '-usb',
            '-device', 'usb-tablet',
            '-device', 'virtio-net-pci,netdev=net0',
            '-netdev', "user,id=net0,hostfwd=tcp:127.0.0.1:$StoreHostPort-:$StoreGuestPort",
            '-vnc', "127.0.0.1:$VncDisplay"
        )) {
        $list.Add($item)
    }

    return $list.ToArray()
}

# Moi lan thu dung mot cap log rieng: khong bi trung/ghi de len nhau.
function Start-QemuAttempt {
    param([string]$AccelArg, [string]$Tag)

    $attemptErr = Join-Path $logDir "qemu-$Tag-stderr.log"
    $attemptOut = Join-Path $logDir "qemu-$Tag-stdout.log"
    Remove-Item -Path $attemptErr, $attemptOut -Force -ErrorAction SilentlyContinue

    $proc = Start-Process -FilePath $QemuExe -ArgumentList (Build-QemuArgs $AccelArg) `
        -PassThru -NoNewWindow -RedirectStandardError $attemptErr -RedirectStandardOutput $attemptOut

    return [pscustomobject]@{
        Process = $proc
        Accel   = $AccelArg
        Tag     = $Tag
        StdErr  = $attemptErr
        StdOut  = $attemptOut
    }
}

# QEMU da "san sang" khi cong VNC bat dau LISTENING; neu tien trinh thoat
# truoc do thi coi nhu that bai. Nho vay khong phu thuoc vao 1 con so sleep.
function Wait-QemuReady {
    param(
        [System.Diagnostics.Process]$Process,
        [int]$Port,
        [int]$TimeoutMs = 15000
    )

    $watch = [System.Diagnostics.Stopwatch]::StartNew()
    while ($watch.ElapsedMilliseconds -lt $TimeoutMs) {
        try {
            if ($Process.HasExited) { return $false }
        } catch {
            return $false
        }
        if (Test-PortInUse -Port $Port) { return $true }
        Start-Sleep -Milliseconds 400
    }

    try { return (-not $Process.HasExited) } catch { return $false }
}

# Thu lan luot: python -m websockify -> py -3 -m websockify -> websockify.exe.
function Resolve-WebsockifyCommand {
    $candidates = @(
        [pscustomobject]@{ Exe = 'python'; PreArgs = @('-m', 'websockify'); Probe = @('-c', 'import websockify') },
        [pscustomobject]@{ Exe = 'py'; PreArgs = @('-3', '-m', 'websockify'); Probe = @('-3', '-c', 'import websockify') },
        [pscustomobject]@{ Exe = 'websockify'; PreArgs = @(); Probe = $null }
    )

    foreach ($candidate in $candidates) {
        $cmd = Get-Command -Name $candidate.Exe -CommandType Application -ErrorAction SilentlyContinue |
            Select-Object -First 1
        if (-not $cmd) { continue }

        if ($null -eq $candidate.Probe) {
            return [pscustomobject]@{ Exe = $cmd.Source; PreArgs = $candidate.PreArgs }
        }

        $probeArgs = $candidate.Probe
        $exitCode = 1
        $savedPreference = $ErrorActionPreference
        try {
            # Ha muc do loi de stderr cua probe khong bien thanh exception.
            $ErrorActionPreference = 'Continue'
            $null = & $cmd.Source @probeArgs 2>&1 | Out-Null
            $exitCode = $LASTEXITCODE
        } catch {
            $exitCode = 1
        } finally {
            $ErrorActionPreference = $savedPreference
        }

        if ($exitCode -eq 0) {
            return [pscustomobject]@{ Exe = $cmd.Source; PreArgs = $candidate.PreArgs }
        }
    }

    return $null
}

function Stop-QemuProcess {
    param([System.Diagnostics.Process]$Process)

    if ($null -eq $Process) { return }
    try {
        if (-not $Process.HasExited) {
            [Console]::WriteLine("Dang tat QEMU (PID=$($Process.Id))...")
            Stop-Process -Id $Process.Id -Force -ErrorAction SilentlyContinue
            $null = $Process.WaitForExit(5000)
        }
    } catch {
        # Tien trinh da tat hoac khong con handle -> bo qua.
    }
}

# --- Chuan bi ---------------------------------------------------------------

$FirmwareDir = Resolve-QemuFirmwareDir -Root $QemuRoot -Vga $VgaType

# -vnc 127.0.0.1:0 => TCP 5900; so hien thi VNC = port - 5900.
$VncDisplay = $VncPort - 5900
if ($VncDisplay -lt 0) { throw "VncPort phai >= 5900 (hien tai: $VncPort)" }
if ($VncPort -gt 65535) { throw "VncPort khong hop le (hien tai: $VncPort)" }
if ($WebPort -lt 1 -or $WebPort -gt 65535) { throw "WebPort khong hop le (hien tai: $WebPort)" }
if ($VncPort -eq $WebPort) { throw "VncPort va WebPort khong duoc trung nhau (ca hai = $VncPort)" }

$portChecks = @(
    [pscustomobject]@{ Port = $VncPort; Desc = 'VNC cua QEMU' },
    [pscustomobject]@{ Port = $WebPort; Desc = 'noVNC / websockify' },
    [pscustomobject]@{ Port = $StoreHostPort; Desc = 'TrueOS Store (hostfwd 8091 -> 8090)' }
)

foreach ($check in $portChecks) {
    if (Test-PortInUse -Port $check.Port) {
        throw ("Port $($check.Port) ($($check.Desc)) dang bi chiem. " +
            'Hay tat tien trinh dang dung port nay, hoac doi port bang tham so ' +
            '(vi du: -VncPort 5901 -WebPort 6081).')
    }
}

$logDir = Join-Path $env:TEMP 'trueos-novnc'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null

# websockify duoc kiem tra TRUOC khi boot VM de khong ton cong khoi dong vo ich.
$websockify = Resolve-WebsockifyCommand
if (-not $websockify) {
    throw ('Khong tim thay websockify. Da thu: python -m websockify, py -3 -m websockify, websockify.exe. ' +
        'Cai bang: python -m pip install websockify')
}
$websockifyDesc = (@($websockify.Exe) + @($websockify.PreArgs)) -join ' '

[Console]::WriteLine('=== TrueOS (Powered by Deepin) QEMU + noVNC Launcher ===')
[Console]::WriteLine("ISO      : $ResolvedIso")
[Console]::WriteLine("VGA      : $VgaType (KMS + Xorg 2D safe)")
if ($FirmwareDir) {
    [Console]::WriteLine("BIOS Dir : $FirmwareDir")
} else {
    [Console]::WriteLine('BIOS Dir : (khong co -L, QEMU tu tim data dir)')
}
[Console]::WriteLine("websockify: $websockifyDesc")

# Canh bao som neu may khong du RAM cho muc -m (tranh QEMU chet kho hieu).
try {
    $totalRamMb = [int]([math]::Round((Get-CimInstance -ClassName Win32_ComputerSystem -ErrorAction Stop).TotalPhysicalMemory / 1MB))
    if ($RamMB -ge ($totalRamMb - 512)) {
        [Console]::WriteLine("CANH BAO: may chi co $totalRamMb MB RAM, khong du cho -m $RamMB. Hay giam -RamMB (vi du 2048).")
    }
} catch {
    # Khong doc duoc thong tin RAM -> bo qua canh bao.
}

[Console]::WriteLine('Thu khoi dong QEMU voi WHPX (tang toc phan cung)...')

# --- Khoi dong QEMU ---------------------------------------------------------

$attempt = Start-QemuAttempt -AccelArg 'whpx,kernel-irqchip=off' -Tag 'whpx'

if (-not (Wait-QemuReady -Process $attempt.Process -Port $VncPort)) {
    $whpxLog = $attempt.StdErr
    $whpxErr = Get-LogTail -Path $whpxLog
    [Console]::WriteLine("WHPX khong kha dung hoac QEMU khoi dong that bai: $whpxErr")
    [Console]::WriteLine("Da giu log WHPX tai: $whpxLog")
    [Console]::WriteLine('Chuyen sang TCG multi-thread (cham hon, khong can Hyper-V)...')

    # Chi chay tiep khi tien trinh thu nhat da thoat -> khong bao gio co 2 QEMU.
    Stop-QemuProcess -Process $attempt.Process

    # Cho socket VNC duoc giai phong han truoc khi bind lai.
    $releaseWatch = [System.Diagnostics.Stopwatch]::StartNew()
    while ($releaseWatch.ElapsedMilliseconds -lt 5000 -and (Test-PortInUse -Port $VncPort)) {
        Start-Sleep -Milliseconds 250
    }

    $attempt = Start-QemuAttempt -AccelArg 'tcg,thread=multi' -Tag 'tcg'

    if (-not (Wait-QemuReady -Process $attempt.Process -Port $VncPort)) {
        Stop-QemuProcess -Process $attempt.Process
        $tcgErr = Get-LogTail -Path $attempt.StdErr
        $whpxErrAgain = Get-LogTail -Path $whpxLog
        throw ("QEMU khong the khoi dong voi ca WHPX va TCG.`n" +
            "WHPX: $whpxErrAgain`n" +
            "TCG : $tcgErr`n" +
            "Log : $logDir")
    }
}

$qemuProc = $attempt.Process
$chosenAccel = $attempt.Accel

[Console]::WriteLine("QEMU dang chay (PID=$($qemuProc.Id), accel=$chosenAccel, VNC=127.0.0.1:$VncPort)")
[Console]::WriteLine("Mo noVNC tai: http://127.0.0.1:$WebPort/vnc.html?autoconnect=true&resize=scale")
[Console]::WriteLine("TrueOS Store (sau khi boot xong): http://127.0.0.1:$StoreHostPort/")
[Console]::WriteLine('Nhan Ctrl+C de dung ca websockify va QEMU.')

$websockifyArgs = New-Object System.Collections.Generic.List[string]
foreach ($preArg in $websockify.PreArgs) { $websockifyArgs.Add($preArg) }
$websockifyArgs.Add('--web'); $websockifyArgs.Add($NoVncDir)
$websockifyArgs.Add("127.0.0.1:$WebPort"); $websockifyArgs.Add("127.0.0.1:$VncPort")
$websockifyArgArray = $websockifyArgs.ToArray()

try {
    & $websockify.Exe @websockifyArgArray
    $webExit = $LASTEXITCODE
    if ($null -ne $webExit -and $webExit -ne 0) {
        [Console]::WriteLine("websockify da thoat voi ma loi: $webExit")
        [Console]::WriteLine("Log QEMU: $($attempt.StdErr)")
    }
} finally {
    # Ctrl+C trong PowerShell 5.1 van chay khoi finally: tat QEMU truoc khi thoat.
    Stop-QemuProcess -Process $qemuProc
}
