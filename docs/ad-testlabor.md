# Active-Directory-Testlabor

So baue ich eine kleine Windows-Domäne in einer virtuellen Maschine, um die Skripte
gefahrlos zu testen – ohne echte Firmendaten.

## 1. Virtuelle Maschine

| | |
|---|---|
| Software | VirtualBox, Hyper-V oder UTM (Mac) |
| Betriebssystem | Windows Server 2022 – kostenlose 180-Tage-Testversion von Microsoft |
| Ressourcen | 2 CPU-Kerne, 4 GB RAM, 60 GB Festplatte |
| Netzwerk | internes Netz / NAT |

## 2. Domänencontroller einrichten

In einer PowerShell als Administrator auf dem Server:

```powershell
# Feste IP-Adresse vergeben (Beispiel)
New-NetIPAddress -InterfaceAlias "Ethernet" -IPAddress 192.168.50.10 -PrefixLength 24

# Rolle installieren und neue Domäne "firma.local" anlegen
Install-WindowsFeature AD-Domain-Services -IncludeManagementTools
Install-ADDSForest -DomainName "firma.local" -InstallDns
```

Der Server startet neu und ist danach Domänencontroller.

## 3. Struktur wie in einer kleinen Firma

```powershell
New-ADOrganizationalUnit -Name "Mitarbeiter" -Path "DC=firma,DC=local"
"GG_Alle_Mitarbeiter","GG_VPN","GG_Buchhaltung","GG_DATEV","GG_Vertrieb","GG_CRM","GG_IT","GG_Admins_Read" |
    ForEach-Object { New-ADGroup -Name $_ -GroupScope Global -Path "OU=Mitarbeiter,DC=firma,DC=local" }
```

## 4. Onboarding testen

```powershell
# 1) Konten vorbereiten (Python)
python -m supportkit onboarding samples\neue_mitarbeiter.csv --domain firma.local --groups samples\gruppen.json --out ausgabe

# 2) Trockenlauf: zeigt nur, was passieren würde
.\powershell\New-UsersFromCsv.ps1 -Path ausgabe\accounts.csv -OU "OU=Mitarbeiter,DC=firma,DC=local" -WhatIf

# 3) Wirklich anlegen
.\powershell\New-UsersFromCsv.ps1 -Path ausgabe\accounts.csv -OU "OU=Mitarbeiter,DC=firma,DC=local"

# 4) Kontrolle
Get-ADUser -Filter * -SearchBase "OU=Mitarbeiter,DC=firma,DC=local" -Properties Department, MemberOf |
    Select-Object SamAccountName, Department, @{n='Gruppen'; e={ ($_.MemberOf | ForEach-Object { ($_ -split ',')[0] -replace 'CN=' }) -join ', ' }}
```

## Typische Support-Aufgaben zum Üben

- Passwort zurücksetzen: `Set-ADAccountPassword anna.mueller2 -Reset` und `Unlock-ADAccount anna.mueller2`
- Gesperrte Konten finden: `Search-ADAccount -LockedOut`
- Mitarbeiter verlässt die Firma: Konto deaktivieren, aus Gruppen entfernen, in OU „Ausgeschieden" verschieben
- Inaktive Konten (90 Tage) finden: `Search-ADAccount -AccountInactive -TimeSpan 90.00:00:00 -UsersOnly`
