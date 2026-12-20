# Synthetic only. / 仅使用合成记录。
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/preflight.ps1"

$cpu = [pscustomobject]@{Architecture=9}
$gpu = [pscustomobject]@{PNPClass='Display'; CompatibleID=@('PCI\CC_030200','PRIVATE')}
$usb = [pscustomobject]@{PNPClass='USB'; CompatibleID=@('pci\cc_0c0330')}
$kbd = [pscustomobject]@{PNPClass='Keyboard'; CompatibleID=@('USB\Class_03&SubClass_01&Prot_01')}
$hdd = [pscustomobject]@{PNPClass='SCSIAdapter'; CompatibleID=@('PCI\CC_010802')}
$unknown = [pscustomobject]@{PNPClass='USB'; CompatibleID=$null}
$normal = ConvertTo-PaosObservation Uefi @($cpu) @($gpu,$usb,$kbd,$hdd,$unknown)
foreach ($key in @('x86_64','uefi','keyboard','pci_display','xhci','nvme','usb_boot_keyboard')) {
    if ($normal.$key -isnot [bool] -or !$normal.$key) { throw "expected observation for $key" }
}
if ($normal.ahci -isnot [bool] -or $normal.ahci) { throw 'unexpected AHCI' }
if (($normal | ConvertTo-Json -Compress) -match 'PRIVATE|PCI\\|USB\\') { throw 'raw identifiers' }

$missing = ConvertTo-PaosObservation '' @() @()
$large = ConvertTo-PaosObservation 'other' (@($cpu)*9) (@($gpu)*129)
$legacy = ConvertTo-PaosObservation Bios @([pscustomobject]@{Architecture=12}) @($unknown,$hdd)
foreach ($item in @($normal,$missing,$large,$legacy)) {
    if ($item.activation_allowed -isnot [bool] -or $item.activation_allowed -or
        $item.physical_evidence -ne 'not_run') { throw 'unexpected permission' }
    if (@($item.PSObject.Properties).Count -ne 11) { throw 'unexpected fields' }
}
foreach ($item in @($missing,$large)) {
    foreach ($field in $item.PSObject.Properties) {
        if ($field.Name -notin @('activation_allowed','physical_evidence','schema') -and
            $null -ne $field.Value) { throw 'expected unknown' }
    }
}
if ($null -ne $legacy.xhci -or $null -ne $legacy.usb_boot_keyboard -or
    !$legacy.nvme -or $legacy.x86_64 -or $legacy.uefi) { throw 'bad partial report' }
'PASS Windows preflight fixtures / synthetic only'
