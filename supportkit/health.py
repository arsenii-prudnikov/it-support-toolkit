"""Health check: free disk space and backup freshness.

Exit codes follow the Nagios/Icinga convention so the script can run in monitoring:
0 = OK, 1 = WARNUNG, 2 = KRITISCH.
"""

from __future__ import annotations

import shutil
import time
from dataclasses import dataclass
from pathlib import Path

OK, WARN, CRIT = 0, 1, 2
LABEL = {OK: "OK", WARN: "WARNUNG", CRIT: "KRITISCH"}
ICON = {OK: "✅", WARN: "⚠️ ", CRIT: "❌"}


@dataclass
class Check:
    name: str
    status: int
    detail: str


def check_disk(path: str, warn_pct: float = 80, crit_pct: float = 90) -> Check:
    try:
        usage = shutil.disk_usage(path)
    except OSError as exc:
        return Check(f"Speicher {path}", CRIT, f"nicht lesbar: {exc}")
    used_pct = usage.used / usage.total * 100
    free_gb = usage.free / 1024**3
    status = CRIT if used_pct >= crit_pct else WARN if used_pct >= warn_pct else OK
    return Check(f"Speicher {path}", status, f"{used_pct:.0f} % belegt, {free_gb:.1f} GB frei")


def check_backup(folder: str, max_age_hours: float = 26, pattern: str = "*",
                 now: float | None = None) -> Check:
    """The newest file matching `pattern` must be younger than `max_age_hours`.

    26 hours instead of 24 leaves room for a nightly backup that runs a little late.
    """
    now = now if now is not None else time.time()
    root = Path(folder)
    if not root.is_dir():
        return Check(f"Backup {folder}", CRIT, "Ordner nicht gefunden")
    files = [p for p in root.rglob(pattern) if p.is_file()]
    if not files:
        return Check(f"Backup {folder}", CRIT, "keine Sicherungsdatei gefunden")
    newest = max(files, key=lambda p: p.stat().st_mtime)
    age_h = (now - newest.stat().st_mtime) / 3600
    if newest.stat().st_size == 0:
        return Check(f"Backup {folder}", CRIT, f"neueste Datei {newest.name} ist leer (0 Byte)")
    status = CRIT if age_h > max_age_hours * 2 else WARN if age_h > max_age_hours else OK
    return Check(f"Backup {folder}", status, f"neueste Datei {newest.name}, {age_h:.1f} h alt")


def run(disks: list[str], backups: list[str], warn: float, crit: float, max_age: float,
        pattern: str) -> int:
    checks = [check_disk(d, warn, crit) for d in disks]
    checks += [check_backup(b, max_age, pattern) for b in backups]
    for c in checks:
        print(f"{ICON[c.status]} {LABEL[c.status]:<9} {c.name}: {c.detail}")
    worst = max((c.status for c in checks), default=OK)
    print(f"\nGesamtstatus: {LABEL[worst]}")
    return worst
