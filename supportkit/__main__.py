"""Command line: python -m supportkit <onboarding|health|logs|inventory> ..."""

from __future__ import annotations

import argparse
import sys

from . import health, inventory, logreport, onboarding


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="supportkit", description="IT-Support Toolkit")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("onboarding", help="Neue Mitarbeiter aus CSV/Excel → Konten für AD")
    p.add_argument("input", help="CSV oder Excel mit Vorname, Nachname, Abteilung, Position, Startdatum")
    p.add_argument("--domain", required=True, help="z. B. firma.de")
    p.add_argument("--groups", help="JSON: Abteilung → AD-Gruppen ('*' = für alle)")
    p.add_argument("--existing", help="CSV mit vorhandenen Konten (Spalte SamAccountName)")
    p.add_argument("--out", default="ausgabe", help="Ausgabeordner")
    p.add_argument("--company", default="unserem Unternehmen")
    p.add_argument("--helpdesk", default="der Durchwahl -100")

    p = sub.add_parser("health", help="Speicherplatz und Backups prüfen")
    p.add_argument("--disk", action="append", default=[], help="Laufwerk/Pfad, mehrfach möglich")
    p.add_argument("--backup", action="append", default=[], help="Backup-Ordner, mehrfach möglich")
    p.add_argument("--warn", type=float, default=80, help="Warnung ab %% belegt")
    p.add_argument("--crit", type=float, default=90, help="Kritisch ab %% belegt")
    p.add_argument("--max-age", type=float, default=26, help="Backup max. Alter in Stunden")
    p.add_argument("--pattern", default="*", help="Dateimuster der Sicherungen, z. B. *.bak")

    p = sub.add_parser("logs", help="Fehlerbericht aus Logdateien / Windows-Ereignissen")
    p.add_argument("paths", nargs="+")
    p.add_argument("--out", help="Bericht als Markdown speichern")
    p.add_argument("--top", type=int, default=10)

    p = sub.add_parser("inventory", help="Inventar-CSVs → Excel-Übersicht mit Ampel")
    p.add_argument("paths", nargs="+", help="CSV-Dateien oder Ordner")
    p.add_argument("--out", default="inventar.xlsx")
    p.add_argument("--require", action="append", default=[], help="Pflichtsoftware, mehrfach möglich")

    args = parser.parse_args(argv)
    if args.command == "onboarding":
        return onboarding.run(args.input, args.out, args.domain, args.groups, args.existing,
                              args.company, args.helpdesk)
    if args.command == "health":
        if not args.disk and not args.backup:
            args.disk = ["/" if sys.platform != "win32" else "C:\\"]
        return health.run(args.disk, args.backup, args.warn, args.crit, args.max_age, args.pattern)
    if args.command == "logs":
        return logreport.run(args.paths, args.out, args.top)
    return inventory.run(args.paths, args.out, args.require)


if __name__ == "__main__":
    sys.exit(main())
