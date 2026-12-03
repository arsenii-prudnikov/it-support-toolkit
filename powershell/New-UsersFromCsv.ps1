<#
.SYNOPSIS
    Legt Active-Directory-Benutzer aus der accounts.csv des Onboarding-Tools an.

.DESCRIPTION
    Liest accounts.csv (erstellt mit `python -m supportkit onboarding`), legt jedes Konto
    in der angegebenen OU an, setzt das Erstpasswort (muss bei der ersten Anmeldung
    geändert werden) und fügt den Benutzer seinen Gruppen hinzu.
    Vorhandene Konten werden übersprungen, nicht überschrieben.

    Erst mit -WhatIf testen: dann zeigt das Skript nur, was es tun würde.

.EXAMPLE
    .\New-UsersFromCsv.ps1 -Path .\ausgabe\accounts.csv -OU "OU=Mitarbeiter,DC=firma,DC=local" -WhatIf
    .\New-UsersFromCsv.ps1 -Path .\ausgabe\accounts.csv -OU "OU=Mitarbeiter,DC=firma,DC=local"
#>
[Diagnostics.CodeAnalysis.SuppressMessageAttribute(
    'PSAvoidUsingConvertToSecureStringWithPlainText', '',
    Justification = 'Das Erstpasswort kommt aus accounts.csv, muss bei der ersten Anmeldung geändert werden; die Datei wird nach der Übergabe gelöscht.')]
[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory)] [string] $Path,
    [Parameter(Mandatory)] [string] $OU,
    [string] $LogPath = ".\onboarding-log.csv"
)

Import-Module ActiveDirectory -ErrorAction Stop

$users = Import-Csv -Path $Path -Delimiter ';' -Encoding UTF8
$log = New-Object System.Collections.Generic.List[object]

foreach ($u in $users) {
    $sam = $u.SamAccountName
    try {
        if (Get-ADUser -Filter "SamAccountName -eq '$sam'" -ErrorAction SilentlyContinue) {
            Write-Warning "$sam existiert bereits – übersprungen."
            $log.Add([pscustomobject]@{ Benutzer = $sam; Ergebnis = 'übersprungen (existiert)' })
            continue
        }

        $params = @{
            Name                  = "$($u.GivenName) $($u.Surname)"
            GivenName             = $u.GivenName
            Surname               = $u.Surname
            DisplayName           = "$($u.GivenName) $($u.Surname)"
            SamAccountName        = $sam
            UserPrincipalName     = $u.UserPrincipalName
            EmailAddress          = $u.Email
            Department            = $u.Department
            Title                 = $u.Title
            Path                  = $OU
            AccountPassword       = (ConvertTo-SecureString $u.InitialPassword -AsPlainText -Force)
            ChangePasswordAtLogon = $true
            Enabled               = $true
        }

        if ($PSCmdlet.ShouldProcess($sam, 'AD-Benutzer anlegen')) {
            New-ADUser @params -ErrorAction Stop
            foreach ($group in ($u.Groups -split ',' | Where-Object { $_ })) {
                Add-ADGroupMember -Identity $group -Members $sam -ErrorAction Stop
            }
            Write-Host "Angelegt: $sam" -ForegroundColor Green
            $log.Add([pscustomobject]@{ Benutzer = $sam; Ergebnis = 'angelegt' })
        }
    }
    catch {
        Write-Warning "Fehler bei ${sam}: $($_.Exception.Message)"
        $log.Add([pscustomobject]@{ Benutzer = $sam; Ergebnis = "Fehler: $($_.Exception.Message)" })
    }
}

$log | Export-Csv -Path $LogPath -Delimiter ';' -NoTypeInformation -Encoding UTF8
Write-Host "`nProtokoll: $LogPath"
