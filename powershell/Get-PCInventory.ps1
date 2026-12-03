<#
.SYNOPSIS
    Erfasst Hardware, Betriebssystem und installierte Software eines Windows-PCs.

.DESCRIPTION
    Schreibt eine CSV-Zeile pro PC (eine Datei je Computer) in den Zielordner.
    Läuft lokal, per Anmeldeskript/GPO oder über Invoke-Command auf vielen PCs.
    Die CSVs fasst danach `python -m supportkit inventory <Ordner>` zu einer
    Excel-Übersicht mit Ampel zusammen.

.EXAMPLE
    .\Get-PCInventory.ps1 -OutDir \\server\it\inventar
#>
param(
    [string] $OutDir = ".\inventar"
)

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

$cs   = Get-CimInstance Win32_ComputerSystem
$os   = Get-CimInstance Win32_OperatingSystem
$cpu  = Get-CimInstance Win32_Processor | Select-Object -First 1
$disk = Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='$($env:SystemDrive)'"

# Installierte Programme stehen in der Registry (64- und 32-Bit-Zweig).
$keys = @(
    'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*'
)
$software = Get-ItemProperty $keys -ErrorAction SilentlyContinue |
    Where-Object { $_.DisplayName -and -not $_.SystemComponent } |
    Select-Object -ExpandProperty DisplayName -Unique |
    Sort-Object

$row = [pscustomobject]@{
    ComputerName = $env:COMPUTERNAME
    User         = $cs.UserName
    OS           = $os.Caption
    OSVersion    = $os.Version
    CPU          = $cpu.Name.Trim()
    RAMGB        = [math]::Round($cs.TotalPhysicalMemory / 1GB)
    DiskSizeGB   = [math]::Round($disk.Size / 1GB)
    DiskFreeGB   = [math]::Round($disk.FreeSpace / 1GB)
    UptimeDays   = [math]::Floor(((Get-Date) - $os.LastBootUpTime).TotalDays)
    Software     = ($software -join ';')
    Collected    = (Get-Date -Format 'yyyy-MM-dd HH:mm')
}

$file = Join-Path $OutDir "$($env:COMPUTERNAME).csv"
$row | Export-Csv -Path $file -Delimiter ';' -NoTypeInformation -Encoding UTF8
Write-Host "Inventar gespeichert: $file ($($software.Count) Programme)"
