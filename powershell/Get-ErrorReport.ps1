<#
.SYNOPSIS
    Exportiert kritische Ereignisse und Fehler aus den Windows-Ereignisprotokollen.

.DESCRIPTION
    Holt Ereignisse der Stufen "Kritisch" und "Fehler" der letzten Stunden aus
    System und Application und speichert sie als CSV. Den Bericht mit den
    häufigsten Problemen erstellt danach:
        python -m supportkit logs ereignisse.csv --out bericht.md

.EXAMPLE
    .\Get-ErrorReport.ps1 -Hours 24 -OutFile .\ereignisse.csv
#>
param(
    [int] $Hours = 24,
    [string[]] $LogName = @('System', 'Application'),
    [string] $OutFile = '.\ereignisse.csv'
)

$filter = @{
    LogName   = $LogName
    Level     = 1, 2            # 1 = Kritisch, 2 = Fehler
    StartTime = (Get-Date).AddHours(-$Hours)
}

$events = Get-WinEvent -FilterHashtable $filter -ErrorAction SilentlyContinue |
    Select-Object @{ n = 'TimeCreated'; e = { $_.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss') } },
                  LevelDisplayName, ProviderName, Id,
                  @{ n = 'Message'; e = { ($_.Message -split "`r?`n")[0] } }

$events | Export-Csv -Path $OutFile -Delimiter ';' -NoTypeInformation -Encoding UTF8
Write-Host "$(@($events).Count) Ereignisse der letzten $Hours Stunden → $OutFile"
