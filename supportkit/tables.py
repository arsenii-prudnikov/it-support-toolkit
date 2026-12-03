"""Read and write simple tables (CSV or Excel) as lists of dicts."""

from __future__ import annotations

import csv
from pathlib import Path


def read_table(path: str | Path) -> list[dict[str, str]]:
    """Read a CSV (comma or semicolon) or .xlsx file. Header names are stripped."""
    path = Path(path)
    if path.suffix.lower() in (".xlsx", ".xlsm"):
        return _read_excel(path)

    text = path.read_text(encoding="utf-8-sig")  # utf-8-sig removes the BOM that Excel adds
    lines = text.splitlines()
    if not lines:
        return []
    header = lines[0]
    # German Excel writes ";", most other tools ",". The header tells us which one.
    delimiter = max(";,\t", key=header.count) if any(d in header for d in ";,\t") else ";"
    rows = csv.DictReader(lines, delimiter=delimiter)
    return [_clean(row) for row in rows if any((v or "").strip() for v in row.values())]


def _read_excel(path: Path) -> list[dict[str, str]]:
    from openpyxl import load_workbook

    sheet = load_workbook(path, read_only=True, data_only=True).active
    rows = sheet.iter_rows(values_only=True)
    header = [str(h or "").strip() for h in next(rows)]
    result = []
    for values in rows:
        if not any(v not in (None, "") for v in values):
            continue
        result.append(_clean(dict(zip(header, ("" if v is None else str(v) for v in values)))))
    return result


def _clean(row: dict) -> dict[str, str]:
    return {str(k).strip(): (v or "").strip() for k, v in row.items() if k is not None}


def write_csv(path: str | Path, rows: list[dict], fieldnames: list[str]) -> None:
    """Write a semicolon CSV that German Excel opens correctly."""
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=";")
        writer.writeheader()
        writer.writerows(rows)
