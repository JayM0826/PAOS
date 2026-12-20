# Offline Windows inventory for the Full lab. No raw inventory leaves the query.
# Full 实验用 Windows 离线预检，仅输出固定类别。非实机验收。
function ConvertTo-PaosObservation {
    param([string]$Firmware, [object[]]$Processors, [object[]]$Devices)
    $uefi = switch ($Firmware) { 'Uefi' { $true }; 'Bios' { $false }; default { $null } }
    $x64 = $null
    if ($Processors.Count -ge 1 -and $Processors.Count -le 8) {
        $known = @($Processors | Where-Object { $null -ne $_.Architecture })
        if ($known.Count -eq $Processors.Count) {
            $x64 = @($known | Where-Object { $_.Architecture -ne 9 }).Count -eq 0
        }
    }
    $data = [ordered]@{
        schema='paos.windows.preflight.v1'
        physical_evidence='not_run'
        activation_allowed=$false
        x86_64=$x64
        uefi=$uefi
        keyboard=$null
        pci_display=$null
        xhci=$null
        nvme=$null
        ahci=$null
        usb_boot_keyboard=$null
    }
    if ($Devices.Count -ge 1 -and $Devices.Count -le 128) {
        $data.keyboard = @($Devices | Where-Object PNPClass -EQ 'Keyboard').Count -gt 0
        $tests = @{
            pci_display = @(@('Display'), @('PCI\CC_030000','PCI\CC_030200','PCI\CC_038000'))
            xhci = @(@('USB'), @('PCI\CC_0C0330'))
            nvme = @(@('SCSIAdapter'), @('PCI\CC_010802'))
            ahci = @(@('SCSIAdapter','HDC'), @('PCI\CC_010601'))
            usb_boot_keyboard = @(@('HIDClass','Keyboard','USB'), @('USB\Class_03&SubClass_01&Prot_01'))
        }
        foreach ($name in $tests.Keys) {
            $complete = $true
            $matched = $false
            foreach ($dev in $Devices) {
                if ($tests[$name][0] -notcontains $dev.PNPClass) { continue }
                if (-not $dev.CompatibleID -or $dev.CompatibleID.Count -gt 64) {
                    $complete = $false
                    continue
                }
                foreach ($id in $dev.CompatibleID) {
                    if ($tests[$name][1] -contains $id) { $matched = $true; break }
                }
            }
            if ($matched -or $complete) { $data[$name] = $matched }
        }
    }
    [pscustomobject]$data
}

function Get-PaosWindowsObservation {
    $ErrorActionPreference = 'Stop'
    $job = $null
    if ($env:OS -eq 'Windows_NT') {
        try {
            $job = Start-Job -ArgumentList $PSCommandPath -ScriptBlock {
                param($scriptPath)
                . $scriptPath
                $ProgressPreference = 'SilentlyContinue'
                $WarningPreference = 'SilentlyContinue'
                $ErrorActionPreference = 'Stop'
                $firmware = ''
                $devices = @()
                $cpus = @()
                try { $firmware = [string](Get-ComputerInfo -Property BiosFirmwareType).BiosFirmwareType } catch {}
                try {
                    $cpus = @(Get-CimInstance Win32_Processor -Property Architecture -OperationTimeoutSec 5 |
                        Select-Object -First 9 -Property Architecture)
                } catch {}
                try {
                    $filter = "Present = TRUE AND ConfigManagerErrorCode = 0 AND " +
                        "(PNPClass = 'USB' OR PNPClass = 'SCSIAdapter' OR PNPClass = 'HDC' OR " +
                        "PNPClass = 'HIDClass' OR PNPClass = 'Display' OR PNPClass = 'Keyboard')"
                    $devices = @(Get-CimInstance Win32_PnPEntity -Filter $filter -Property CompatibleID,PNPClass -OperationTimeoutSec 5 |
                        Select-Object -First 129 -Property CompatibleID,PNPClass)
                } catch {}
                ConvertTo-PaosObservation $firmware $cpus $devices | ConvertTo-Json -Compress
            }
            $done = Wait-Job -Job $job -Timeout 20
            if ($done -and $done.State -eq 'Completed') {
                $reply = @(Receive-Job -Job $job)
                if ($reply.Count -eq 1) { return $reply[0] }
            }
        } catch {
            # An unavailable provider is not a negative hardware observation.
        } finally {
            if ($job) { Remove-Job -Job $job -Force -ErrorAction SilentlyContinue }
        }
    }
    ConvertTo-PaosObservation '' @() @() | ConvertTo-Json -Compress
}

if ($MyInvocation.InvocationName -ne '.') { Get-PaosWindowsObservation }
