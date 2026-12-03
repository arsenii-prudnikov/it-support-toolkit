<#
.SYNOPSIS
    Prüft freien Speicher aller Festplatten und das Alter der letzten Sicherung.

.DESCRIPTION
    Rückgabewert wie bei Nagios/Icinga: 0 = OK, 1 = Warnung, 2 = kritisch.
    Eignet sich für die Windows-Aufgabenplanung (z. B. jeden Morgen um 7 Uhr).

.EXAMPLE
    .\Test-DiskAndBackup.ps1 -BackupPath D:\Backup -BackupFilter *.vbk -MaxAgeHours 26
#>
param(
    [int] $WarnPercent = 80,
    [int] $CritPercent = 90,
    [string] $BackupPath,
    [string] $BackupFilter = '*',
    [int] $MaxAgeHours = 26
)

$worst = 0
function Report($status, $text) {
    $label = @('OK', 'WARNUNG', 'KRITISCH')[$status]
    $color = @('Green', 'Yellow', 'Red')[$status]
    Write-Host ("{0,-9} {1}" -f $label, $text) -ForegroundColor $color
    if ($status -gt $script:worst) { $script:worst = $status }
}

foreach ($d in Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3') {
    if (-not $d.Size) { continue }
    $used = [math]::Round((1 - $d.FreeSpace / $d.Size) * 100)
    $free = [math]::Round($d.FreeSpace / 1GB, 1)
    $status = if ($used -ge $CritPercent) { 2 } elseif ($used -ge $WarnPercent) { 1 } else { 0 }
    Report $status "Laufwerk $($d.DeviceID): $used % belegt, $free GB frei"
}

if ($BackupPath) {
    if (-not (Test-Path $BackupPath)) {
        Report 2 "Backup-Ordner $BackupPath nicht gefunden"
    }
    else {
        $newest = Get-ChildItem $BackupPath -Filter $BackupFilter -File -Recurse |
            Sort-Object LastWriteTime -Descending | Select-Object -First 1
        if (-not $newest) {
            Report 2 "Keine Sicherung ($BackupFilter) in $BackupPath"
        }
        elseif ($newest.Length -eq 0) {
            Report 2 "Neueste Sicherung $($newest.Name) ist leer (0 Byte)"
        }
        else {
            $age = [math]::Round(((Get-Date) - $newest.LastWriteTime).TotalHours, 1)
            $status = if ($age -gt 2 * $MaxAgeHours) { 2 } elseif ($age -gt $MaxAgeHours) { 1 } else { 0 }
            Report $status "Letzte Sicherung $($newest.Name), $age h alt"
        }
    }
}

exit $worst
