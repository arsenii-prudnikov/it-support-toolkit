"""Onboarding: turn a list of new employees into ready-to-import user accounts.

Input:  CSV/Excel with columns Vorname, Nachname, Abteilung, Position, Startdatum
Output: accounts.csv (for New-UsersFromCsv.ps1 / Active Directory),
        one welcome letter per person, and a list of rows that need fixing.
"""

from __future__ import annotations

import json
import re
import secrets
import string
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from .tables import read_table, write_csv

REQUIRED = ("Vorname", "Nachname", "Abteilung")
ACCOUNT_FIELDS = [
    "GivenName", "Surname", "SamAccountName", "UserPrincipalName", "Email",
    "Department", "Title", "Groups", "StartDate", "InitialPassword",
]
UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss", "Ä": "ae", "Ö": "oe", "Ü": "ue"})
# Characters people mix up when reading a password from paper (0/O, 1/l/I).
AMBIGUOUS = set("0O1lI")
SAM_MAX = 20  # Active Directory limit for the pre-Windows-2000 logon name


@dataclass
class Result:
    accounts: list[dict] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def ascii_name(name: str) -> str:
    """'Jörg-Peter' -> 'joerg-peter', 'Çelik' -> 'celik'."""
    name = name.translate(UMLAUTS)
    name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    name = name.lower().replace(" ", "-")
    return re.sub(r"[^a-z\-]", "", name).strip("-")


def _unique(base: str, taken: set[str], limit: int | None = None) -> str:
    """base, base2, base3, ... — the first one not yet taken, cut to `limit` characters."""
    cut = (lambda s, keep: s[:keep].rstrip(".-")) if limit else (lambda s, keep: s)
    candidate, n = cut(base, limit), 2
    while candidate in taken:
        suffix = str(n)
        candidate = cut(base, (limit or len(base) + len(suffix)) - len(suffix)) + suffix
        n += 1
    taken.add(candidate)
    return candidate


def make_username(first: str, last: str, taken: set[str]) -> str:
    """Logon name vorname.nachname, at most 20 characters (AD limit)."""
    return _unique(f"{ascii_name(first)}.{ascii_name(last)}", taken, SAM_MAX)


def make_mail_name(first: str, last: str, taken: set[str]) -> str:
    """Mail address part: never shortened, so 'joerg-peter.weisshaupt' stays complete."""
    return _unique(f"{ascii_name(first)}.{ascii_name(last)}", taken)


def make_password(length: int = 14) -> str:
    """Random password with upper, lower, digit and symbol, without look-alike characters."""
    pools = [
        [c for c in string.ascii_uppercase if c not in AMBIGUOUS],
        [c for c in string.ascii_lowercase if c not in AMBIGUOUS],
        [c for c in string.digits if c not in AMBIGUOUS],
        list("!?#%+-="),
    ]
    chars = [secrets.choice(pool) for pool in pools]  # one of each kind
    everything = [c for pool in pools for c in pool]
    chars += [secrets.choice(everything) for _ in range(length - len(chars))]
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


def parse_date(value: str) -> str:
    """Accept 01.02.2027, 2027-02-01 or an Excel datetime string; return ISO date."""
    value = value.strip()
    for fmt in ("%d.%m.%Y", "%Y-%m-%d", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            pass
    raise ValueError(f"unbekanntes Datum '{value}'")


def build_accounts(
    rows: list[dict[str, str]],
    domain: str,
    group_map: dict[str, list[str]] | None = None,
    existing: set[str] | None = None,
) -> Result:
    group_map = group_map or {}
    taken = set(existing or ())
    taken_mail = set(existing or ())
    result = Result()

    for line, row in enumerate(rows, start=2):  # line 1 is the header
        missing = [c for c in REQUIRED if not row.get(c)]
        if missing:
            result.errors.append(f"Zeile {line}: fehlt {', '.join(missing)}")
            continue
        start = ""
        if row.get("Startdatum"):
            try:
                start = parse_date(row["Startdatum"])
            except ValueError as exc:
                result.errors.append(f"Zeile {line}: {exc}")
                continue

        sam = make_username(row["Vorname"], row["Nachname"], taken)
        mail = f'{make_mail_name(row["Vorname"], row["Nachname"], taken_mail)}@{domain}'
        department = row["Abteilung"]
        groups = group_map.get("*", []) + group_map.get(department, [])
        if department not in group_map:
            result.errors.append(
                f"Zeile {line}: Hinweis – keine Gruppen für Abteilung '{department}' hinterlegt"
            )
        result.accounts.append({
            "GivenName": row["Vorname"],
            "Surname": row["Nachname"],
            "SamAccountName": sam,
            "UserPrincipalName": mail,
            "Email": mail,
            "Department": department,
            "Title": row.get("Position", ""),
            "Groups": ",".join(groups),
            "StartDate": start,
            "InitialPassword": make_password(),
        })
    return result


WELCOME = """Willkommen bei {company}, {GivenName}!

Ab {start} sind Ihre Zugangsdaten aktiv:

  Benutzername:     {SamAccountName}
  E-Mail:           {Email}
  Erstes Passwort:  {InitialPassword}

Bitte ändern Sie das Passwort bei der ersten Anmeldung.
Fragen? Die IT erreichen Sie unter {helpdesk}.

Ihr IT-Support
"""


def write_outputs(result: Result, out_dir: Path, company: str, helpdesk: str) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    write_csv(out_dir / "accounts.csv", result.accounts, ACCOUNT_FIELDS)
    letters = out_dir / "willkommensbriefe"
    letters.mkdir(exist_ok=True)
    for acc in result.accounts:
        start = acc["StartDate"] and datetime.fromisoformat(acc["StartDate"]).strftime("%d.%m.%Y")
        text = WELCOME.format(company=company, helpdesk=helpdesk, start=start or "sofort", **acc)
        (letters / f"{acc['SamAccountName']}.txt").write_text(text, encoding="utf-8")
    (out_dir / "fehler.txt").write_text("\n".join(result.errors) + ("\n" if result.errors else ""),
                                        encoding="utf-8")


def run(input_path: str, out_dir: str, domain: str, groups: str | None, existing: str | None,
        company: str, helpdesk: str) -> int:
    group_map = json.loads(Path(groups).read_text(encoding="utf-8")) if groups else {}
    existing_names = set()
    if existing:
        existing_names = {r.get("SamAccountName", "").lower() for r in read_table(existing)} - {""}
    result = build_accounts(read_table(input_path), domain, group_map, existing_names)
    write_outputs(result, Path(out_dir), company, helpdesk)

    print(f"✅ {len(result.accounts)} Konten vorbereitet → {Path(out_dir) / 'accounts.csv'}")
    for err in result.errors:
        print(f"⚠️  {err}")
    print("🔒 accounts.csv enthält Erstpasswörter: nach der Übergabe löschen.")
    hard_errors = [e for e in result.errors if "Hinweis" not in e]
    return 1 if hard_errors else 0
