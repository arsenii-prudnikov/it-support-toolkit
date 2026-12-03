"""Inventory report: merge the CSVs from Get-PCInventory.ps1 into one Excel overview.

Each PC gets traffic-light flags, so the team sees at a glance which devices need
attention: little free disk space, too little RAM, an outdated Windows, missing software.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from .tables import read_table

MIN_FREE_PCT = 15
MIN_RAM_GB = 8
MAX_UPTIME_DAYS = 30
OUTDATED_OS = ("Windows 7", "Windows 8", "Windows 10")  # Windows 10 support ended 14.10.2025


def _num(value: str) -> float:
    try:
        return float(value.replace(",", "."))
    except (ValueError, AttributeError):
        return 0.0


def assess(pc: dict[str, str], required: list[str]) -> list[str]:
    """Return a list of problems for one PC (empty list = all good)."""
    problems = []
    size, free = _num(pc.get("DiskSizeGB", "")), _num(pc.get("DiskFreeGB", ""))
    if size and free / size * 100 < MIN_FREE_PCT:
        problems.append(f"nur {free:.0f} GB frei ({free / size * 100:.0f} %)")
    ram = _num(pc.get("RAMGB", ""))
    if ram and ram < MIN_RAM_GB:
        problems.append(f"nur {ram:.0f} GB RAM")
    os_name = pc.get("OS", "")
    if any(old in os_name for old in OUTDATED_OS):
        problems.append(f"veraltetes Betriebssystem ({os_name})")
    if _num(pc.get("UptimeDays", "")) > MAX_UPTIME_DAYS:
        problems.append(f"seit {pc['UptimeDays']} Tagen nicht neu gestartet")
    installed = [s.lower() for s in pc.get("Software", "").split(";")]
    for name in required:
        if not any(name.lower() in s for s in installed):
            problems.append(f"fehlt: {name}")
    return problems


def load(paths: list[str]) -> list[dict[str, str]]:
    pcs = []
    for p in paths:
        path = Path(p)
        files = sorted(path.glob("*.csv")) if path.is_dir() else [path]
        for f in files:
            pcs += read_table(f)
    return pcs


def write_excel(pcs: list[dict[str, str]], required: list[str], output: str) -> tuple[int, int]:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    red = PatternFill("solid", fgColor="F8D7DA")
    green = PatternFill("solid", fgColor="D4EDDA")
    bold = Font(bold=True)

    wb = Workbook()
    ws = wb.active
    ws.title = "Geräte"
    columns = ["ComputerName", "User", "OS", "CPU", "RAMGB", "DiskSizeGB", "DiskFreeGB", "UptimeDays"]
    ws.append(columns + ["Status", "Probleme"])
    flagged = 0
    for pc in sorted(pcs, key=lambda p: p.get("ComputerName", "")):
        problems = assess(pc, required)
        flagged += bool(problems)
        ws.append([pc.get(c, "") for c in columns] + [
            "Handlungsbedarf" if problems else "OK", "; ".join(problems)])
        ws.cell(ws.max_row, len(columns) + 1).fill = red if problems else green

    sw = wb.create_sheet("Software")
    sw.append(["Software", "Anzahl Geräte"])
    counts = Counter(s.strip() for pc in pcs for s in pc.get("Software", "").split(";") if s.strip())
    for name, n in counts.most_common():
        sw.append([name, n])

    for sheet in (ws, sw):
        for cell in sheet[1]:
            cell.font = bold
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for i, col in enumerate(sheet.columns, start=1):
            width = max(len(str(c.value or "")) for c in col)
            sheet.column_dimensions[get_column_letter(i)].width = min(max(width + 2, 10), 70)
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    wb.save(output)
    return len(pcs), flagged


def run(paths: list[str], output: str, required: list[str]) -> int:
    pcs = load(paths)
    if not pcs:
        print("❌ Keine Inventar-CSV gefunden.")
        return 2
    total, flagged = write_excel(pcs, required, output)
    print(f"✅ {total} Geräte ausgewertet, {flagged} mit Handlungsbedarf → {output}")
    return 1 if flagged else 0
