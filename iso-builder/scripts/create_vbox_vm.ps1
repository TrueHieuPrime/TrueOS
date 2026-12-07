param(
    [string]$IsoPath = 'D:\TrueEdu-ISO\TrueEdu-OS-v1.0-amd64.iso',
    [string]$VmName = 'TrueEdu-OS-Test',
    [string]$VmBaseDir = 'D:\VirtualBox-VMs',
    [int]$RamMB = 4096,
    [int]$Cpus = 2,
    [switch]$StartVm
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

function Find-VBoxManage {
    foreach ($cand in @(
        'D:\Oracle VM VirtualBox\VBoxManage.exe',
        'F:\Oracle VM VirtualBox\VBoxManage.exe',
        'C:\Program Files\Oracle\VirtualBox\VBoxManage.exe'
    )) {
        if (Test-Path $cand) { return $cand }
    }
    $cmd = Get-Command VBoxManage.exe -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    throw 'Khong tim thay VBoxManage.exe tren he thong.'
}

$VBoxManage = Find-VBoxManage
if (-not (Test-Path $IsoPath)) {
    throw "Khong tim thay file ISO tai: $IsoPath"
}
$ResolvedIso = (Resolve-Path $IsoPath).Path

New-Item -ItemType Directory -Force -Path $VmBaseDir | Out-Null

[Console]::WriteLine("=== TrueEdu OS VirtualBox Setup ===")
[Console]::WriteLine("VBoxManage : $VBoxManage")
[Console]::WriteLine("ISO Path   : $ResolvedIso")
[Console]::WriteLine("VM Name    : $VmName")
[Console]::WriteLine("VM Folder  : $VmBaseDir")

$existingVms = & $VBoxManage list vms 2>&1
if ($existingVms -match "`"$([regex]::Escape($VmName))`"") {
    [Console]::WriteLine("Phat hien VM cu '$VmName', dang xoa de tao lai cau hinh sach...")
    $running = & $VBoxManage list runningvms 2>&1
    if ($running -match "`"$([regex]::Escape($VmName))`"") {
        & $VBoxManage controlvm $VmName poweroff | Out-Null
        Start-Sleep -Seconds 2
    }
    & $VBoxManage unregistervm $VmName --delete
    if ($LASTEXITCODE -ne 0) { throw "Khong the xoa VM cu $VmName" }
}

$vmDir = Join-Path $VmBaseDir $VmName
if (Test-Path $vmDir) {
    Remove-Item -Recurse -Force $vmDir
}

& $VBoxManage createvm --name $VmName --ostype Debian_64 --basefolder $VmBaseDir --register
if ($LASTEXITCODE -ne 0) { throw 'createvm failed' }

& $VBoxManage modifyvm $VmName `
    --memory $RamMB `
    --cpus $Cpus `
    --vram 128 `
    --graphicscontroller vmsvga `
    --ioapic on `
    --acpi on `
    --pae on `
    --rtcuseutc on `
    --boot1 dvd `
    --boot2 disk `
    --boot3 none `
    --boot4 none `
    --clipboard-mode bidirectional `
    --drag-and-drop bidirectional `
    --nic1 nat `
    --natpf1 'trueedu-hub,tcp,127.0.0.1,8766,,8765'
if ($LASTEXITCODE -ne 0) { throw 'modifyvm failed' }

$vdiPath = Join-Path $vmDir "$VmName.vdi"
& $VBoxManage createmedium disk --filename $vdiPath --size 16384 --format VDI
if ($LASTEXITCODE -ne 0) { throw 'createmedium failed' }

& $VBoxManage storagectl $VmName --name 'SATA Controller' --add sata --controller IntelAhci --portcount 2 --bootable on
if ($LASTEXITCODE -ne 0) { throw 'storagectl failed' }

& $VBoxManage storageattach $VmName --storagectl 'SATA Controller' --port 0 --device 0 --type hdd --medium $vdiPath
if ($LASTEXITCODE -ne 0) { throw 'storageattach hdd failed' }

& $VBoxManage storageattach $VmName --storagectl 'SATA Controller' --port 1 --device 0 --type dvddrive --medium $ResolvedIso
if ($LASTEXITCODE -ne 0) { throw 'storageattach dvd failed' }

[Console]::WriteLine('')
[Console]::WriteLine('=== THONG TIN MAY AO DA TAO ===')
& $VBoxManage showvminfo $VmName --machinereadable | Select-String '^(name=|ostype=|memory=|cpus=|vram=|graphicscontroller=|Forwarding|SATA)'

if ($StartVm) {
    [Console]::WriteLine("Dang khoi dong may ao '$VmName' ...")
    & $VBoxManage startvm $VmName --type gui
} else {
    [Console]::WriteLine('')
    [Console]::WriteLine("[HOAN TAT] Mo Oracle VM VirtualBox va bam Start vao '$VmName' (hoac chay voi -StartVm).")
    [Console]::WriteLine("Sau khi boot xong, ban cung co the truy cap TrueEdu Hub tu may that Windows tai: http://127.0.0.1:8766/")
}
