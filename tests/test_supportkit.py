import os
import time
from pathlib import Path

from supportkit import health, inventory, logreport, onboarding
from supportkit.__main__ import main
from supportkit.tables import read_table

SAMPLES = Path(__file__).parent.parent / "samples"


# ---------- onboarding ----------

def test_usernames_handle_umlauts_accents_and_duplicates():
    taken = {"anna.mueller"}
    assert onboarding.make_username("Anna", "Müller", taken) == "anna.mueller2"
    assert onboarding.make_username("Jörg-Peter", "Weißhaupt", taken) == "joerg-peter.weisshau"
    assert onboarding.make_username("Ayşe", "Çelik", taken) == "ayse.celik"
    assert all(len(name) <= 20 for name in taken)


def test_long_duplicate_names_stay_within_ad_limit():
    taken = set()
    first = onboarding.make_username("Maximilian", "Hohenzollern", taken)
    second = onboarding.make_username("Maximilian", "Hohenzollern", taken)
    assert first != second and len(second) <= 20 and second.endswith("2")


def test_password_has_every_character_class_and_no_lookalikes():
    for _ in range(200):
        pw = onboarding.make_password()
        assert len(pw) == 14
        assert any(c.isupper() for c in pw) and any(c.islower() for c in pw)
        assert any(c.isdigit() for c in pw) and any(c in "!?#%+-=" for c in pw)
        assert not set(pw) & onboarding.AMBIGUOUS


def test_build_accounts_from_sample(tmp_path):
    rows = read_table(SAMPLES / "neue_mitarbeiter.csv")
    groups = {"*": ["GG_Alle"], "Buchhaltung": ["GG_Buchhaltung"], "Vertrieb": ["GG_Vertrieb"], "IT": ["GG_IT"]}
    result = onboarding.build_accounts(rows, "firma.de", groups, existing={"anna.mueller"})

    names = [a["SamAccountName"] for a in result.accounts]
    assert names == ["anna.mueller2", "joerg-peter.weisshau", "anna.mueller3", "ayse.celik"]
    first = result.accounts[0]
    assert first["Email"] == "anna.mueller2@firma.de"
    assert first["Groups"] == "GG_Alle,GG_Buchhaltung"
    long_name = result.accounts[1]
    assert long_name["SamAccountName"] == "joerg-peter.weisshau"
    assert long_name["Email"] == "joerg-peter.weisshaupt@firma.de"  # mail is never cut
    assert first["StartDate"] == "2027-02-01"
    assert result.accounts[3]["StartDate"] == "2027-03-01"
    assert any("Zeile 6" in e and "Nachname" in e for e in result.errors)
    assert any("Zeile 7" in e and "Datum" in e for e in result.errors)

    onboarding.write_outputs(result, tmp_path, "Muster GmbH", "-100")
    assert len(read_table(tmp_path / "accounts.csv")) == 4
    letter = (tmp_path / "willkommensbriefe" / "ayse.celik.txt").read_text(encoding="utf-8")
    assert "01.03.2027" in letter and "ayse.celik@firma.de" in letter


def test_excel_input(tmp_path):
    from openpyxl import Workbook

    wb = Workbook()
    wb.active.append(["Vorname", "Nachname", "Abteilung", "Position", "Startdatum"])
    wb.active.append(["Tom", "Becker", "IT", "Admin", None])
    wb.save(tmp_path / "liste.xlsx")
    result = onboarding.build_accounts(read_table(tmp_path / "liste.xlsx"), "firma.de", {"IT": []})
    assert result.accounts[0]["SamAccountName"] == "tom.becker" and not result.errors


def test_read_table_handles_one_column_and_both_delimiters(tmp_path):
    one = tmp_path / "eine_spalte.csv"
    one.write_text("SamAccountName\nanna.mueller\n", encoding="utf-8")
    assert read_table(one) == [{"SamAccountName": "anna.mueller"}]
    comma = tmp_path / "komma.csv"
    comma.write_text("Vorname,Nachname\nTom,Becker\n", encoding="utf-8")
    assert read_table(comma) == [{"Vorname": "Tom", "Nachname": "Becker"}]


def test_onboarding_cli_with_existing_accounts(tmp_path):
    out = tmp_path / "neu" / "ordner"
    main(["onboarding", str(SAMPLES / "neue_mitarbeiter.csv"), "--domain", "firma.de",
          "--existing", str(SAMPLES / "vorhandene_konten.csv"), "--out", str(out)])
    names = [r["SamAccountName"] for r in read_table(out / "accounts.csv")]
    assert "anna.mueller" not in names and "anna.mueller2" in names


def test_reports_create_missing_folders(tmp_path):
    main(["inventory", str(SAMPLES / "inventar"), "--out", str(tmp_path / "a" / "inv.xlsx")])
    main(["logs", str(SAMPLES / "app.log"), "--out", str(tmp_path / "b" / "bericht.md")])
    assert (tmp_path / "a" / "inv.xlsx").exists() and (tmp_path / "b" / "bericht.md").exists()


def test_onboarding_cli(tmp_path):
    code = main(["onboarding", str(SAMPLES / "neue_mitarbeiter.csv"), "--domain", "firma.de",
                 "--groups", str(SAMPLES / "gruppen.json"), "--out", str(tmp_path)])
    assert code == 1  # rows 6 and 7 need fixing
    assert (tmp_path / "fehler.txt").read_text(encoding="utf-8").count("Zeile") >= 2


# ---------- health ----------

def test_disk_thresholds():
    assert health.check_disk("/", warn_pct=0, crit_pct=101).status == health.WARN
    assert health.check_disk("/", warn_pct=100, crit_pct=101).status == health.OK
    assert health.check_disk("/does/not/exist").status == health.CRIT


def test_backup_age_and_empty_file(tmp_path):
    backup = tmp_path / "backup"
    backup.mkdir()
    assert health.check_backup(str(backup)).status == health.CRIT  # no files

    f = backup / "nacht.bak"
    f.write_bytes(b"data")
    now = time.time()
    assert health.check_backup(str(backup), 26, now=now).status == health.OK
    os.utime(f, (now - 30 * 3600, now - 30 * 3600))
    assert health.check_backup(str(backup), 26, now=now).status == health.WARN
    os.utime(f, (now - 60 * 3600, now - 60 * 3600))
    assert health.check_backup(str(backup), 26, now=now).status == health.CRIT

    f.write_bytes(b"")
    assert "leer" in health.check_backup(str(backup), 26).detail


# ---------- logs ----------

def test_similar_errors_are_grouped():
    assert logreport.pattern_of("Login fehlgeschlagen für Benutzer 4711 von 192.168.1.20") == \
        logreport.pattern_of("Login fehlgeschlagen für Benutzer 815 von 192.168.1.33")


def test_report_from_text_log_and_windows_events():
    entries = logreport.load([str(SAMPLES / "app.log"), str(SAMPLES / "ereignisse.csv")])
    assert len(entries) == 13  # the line in a foreign format is skipped
    report = logreport.build_report(entries)
    lines = report.splitlines()
    top = next(l for l in lines if l.startswith("| 1 |"))
    assert "| 3 | auth |" in top  # three failed logins are the biggest problem
    assert "Microsoft-Windows-DNS-Client" in report
    assert "KRITISCH 3" in report


def test_empty_log(tmp_path):
    empty = tmp_path / "leer.log"
    empty.write_text("")
    assert "Keine auswertbaren" in logreport.build_report(logreport.load([str(empty)]))


# ---------- inventory ----------

def test_assess_flags_problems():
    pcs = {p["ComputerName"]: p for p in inventory.load([str(SAMPLES / "inventar")])}
    assert inventory.assess(pcs["PC-BUCH-01"], ["Defender"]) == []
    problems = inventory.assess(pcs["PC-LAGER-02"], ["Defender"])
    text = " ".join(problems)
    assert "RAM" in text and "Windows 10" in text and "frei" in text
    assert "47 Tagen" in text and "fehlt: Defender" in text


def test_inventory_excel(tmp_path):
    from openpyxl import load_workbook

    out = tmp_path / "inventar.xlsx"
    code = main(["inventory", str(SAMPLES / "inventar"), "--out", str(out), "--require", "Defender"])
    assert code == 1
    wb = load_workbook(out)
    rows = list(wb["Geräte"].values)
    assert len(rows) == 4 and rows[0][-2] == "Status"
    status = {r[0]: r[-2] for r in rows[1:]}
    assert status == {"PC-BUCH-01": "OK", "PC-LAGER-02": "Handlungsbedarf", "PC-VERTRIEB-03": "OK"}
    software = dict(list(wb["Software"].values)[1:])
    assert software["Microsoft 365 Apps"] == 3
