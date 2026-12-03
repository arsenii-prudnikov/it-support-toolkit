# 🛠️ IT-Support Toolkit

Werkzeuge für den Alltag im **1st/2nd Level Support**: neue Mitarbeiter anlegen,
PCs inventarisieren, Speicher und Backups prüfen und aus tausenden Logzeilen die
wichtigsten Fehler herausfiltern.

**Python** (läuft auf Windows, macOS, Linux) und **PowerShell** (Windows / Active Directory).

![Tests](https://github.com/arsenii-prudnikov/it-support-toolkit/actions/workflows/tests.yml/badge.svg)

## Wofür?

| Aufgabe im Support | Ohne Toolkit | Mit Toolkit |
|---|---|---|
| 20 neue Mitarbeiter anlegen | Konto für Konto per Hand, Tippfehler in Namen und Gruppen | Excel-Liste → Konten, Gruppen, Erstpasswörter und Willkommensbriefe in einem Durchlauf |
| Überblick über alle PCs | Rundgang durchs Büro, Notizen | eine Excel-Datei mit Ampel: wenig Speicher, zu wenig RAM, Windows 10, fehlender Virenschutz |
| „Läuft das Backup noch?" | erst merken, wenn man es braucht | tägliche Prüfung, Warnung bei alter oder leerer Sicherung |
| Fehlersuche in Logs | tausende Zeilen lesen | Bericht mit den Top-10-Problemen, ähnliche Meldungen zusammengefasst |

## Funktionen

### 1. Onboarding aus Excel/CSV → Active Directory
- Benutzername `vorname.nachname`, auch mit Umlauten und Sonderzeichen (`Jörg-Peter Weißhaupt` → `joerg-peter.weisshau`, `Ayşe Çelik` → `ayse.celik`)
- Doppelte Namen werden erkannt (`anna.mueller2`), auch gegen bereits vorhandene Konten
- AD-Grenze von 20 Zeichen für den Anmeldenamen; E-Mail-Adresse bleibt vollständig
- Gruppen je Abteilung aus einer JSON-Datei
- Sichere Erstpasswörter ohne verwechselbare Zeichen (0/O, 1/l/I), Wechsel bei erster Anmeldung
- Fehlerhafte Zeilen (fehlender Name, falsches Datum) werden gemeldet statt still übersprungen
- `New-UsersFromCsv.ps1` legt die Konten an – mit **`-WhatIf`-Trockenlauf** und Protokoll

### 2. Inventar
- `Get-PCInventory.ps1` erfasst Hardware, Windows-Version, Laufzeit und installierte Software
- `python -m supportkit inventory` fasst alle PCs in einer Excel-Datei mit Ampel zusammen

### 3. Speicher & Backups
- Warnung ab 80 %, kritisch ab 90 % belegt (einstellbar)
- Backup: neueste Sicherung zu alt oder **0 Byte groß** → Alarm
- Rückgabewerte 0/1/2 wie bei Nagios/Icinga, passend für Monitoring und Aufgabenplanung

### 4. Fehlerbericht aus Logs
- Liest Textlogs und Windows-Ereignisse (deutsch und englisch)
- Fasst ähnliche Meldungen zusammen: „Login fehlgeschlagen für Benutzer 4711 von 192.168.1.20" und „… 815 von 192.168.1.33" sind ein Problem
- Ausgabe als Markdown-Tabelle, sortiert nach Häufigkeit

## Schnellstart

```bash
pip install -r requirements.txt

# Onboarding mit Beispieldaten (fiktive Personen)
python -m supportkit onboarding samples/neue_mitarbeiter.csv \
    --domain firma.de --groups samples/gruppen.json \
    --existing samples/vorhandene_konten.csv --out ausgabe

# Speicher und Backup prüfen
python -m supportkit health --disk / --backup /pfad/zu/backups --pattern "*.bak"

# Fehlerbericht aus einem Anwendungslog und exportierten Windows-Ereignissen
python -m supportkit logs samples/app.log samples/ereignisse.csv --out bericht.md

# Inventar-Übersicht, Microsoft Defender ist Pflicht
python -m supportkit inventory samples/inventar --out inventar.xlsx --require Defender
```

Unter Windows:

```powershell
.\powershell\Get-PCInventory.ps1 -OutDir \\server\it\inventar
.\powershell\Test-DiskAndBackup.ps1 -BackupPath D:\Backup -BackupFilter *.vbk
.\powershell\Get-ErrorReport.ps1 -Hours 24 -OutFile ereignisse.csv
.\powershell\New-UsersFromCsv.ps1 -Path ausgabe\accounts.csv -OU "OU=Mitarbeiter,DC=firma,DC=local" -WhatIf
```

## Beispielausgabe

```
✅ 4 Konten vorbereitet → ausgabe/accounts.csv
⚠️  Zeile 6: fehlt Nachname
⚠️  Zeile 7: unbekanntes Datum '31.13.2027'
🔒 accounts.csv enthält Erstpasswörter: nach der Übergabe löschen.
```

| # | Anzahl | Quelle | Meldung (Muster) |
|---|---|---|---|
| 1 | 3 | auth | Login fehlgeschlagen für Benutzer `<N>` von `<IP>` |
| 2 | 2 | db | Datenbank nicht erreichbar, Timeout nach `<N>` s |
| 3 | 2 | Microsoft-Windows-DNS-Client | Timeout bei der Namensauflösung für den Namen fileserver`<N>` |

## Testlabor

Die AD-Skripte werden in einer eigenen Windows-Server-Domäne in einer virtuellen Maschine
getestet, nie direkt in einer echten Firmenumgebung.
Anleitung zum Nachbauen: [docs/ad-testlabor.md](docs/ad-testlabor.md)

## Datenschutz

- Alle Beispieldaten sind erfunden.
- `accounts.csv` enthält Erstpasswörter: nur an die zuständige Person übergeben und danach löschen.
- Ausgabeordner stehen in `.gitignore` und landen nicht auf GitHub.

## Aufbau

```
supportkit/          Python-Paket
├── onboarding.py    Konten, Benutzernamen, Passwörter, Willkommensbriefe
├── inventory.py     Inventar-CSVs → Excel mit Ampel
├── health.py        Speicher- und Backup-Prüfung
├── logreport.py     Fehlerbericht, Gruppierung ähnlicher Meldungen
└── tables.py        CSV/Excel lesen und schreiben
powershell/          Windows- und Active-Directory-Skripte
tests/               automatische Tests (pytest), laufen bei jedem Push auf Windows und Linux
docs/                Anleitung für das AD-Testlabor
```

## Tests

```bash
pip install pytest
python -m pytest
```
