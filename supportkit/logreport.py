"""Log report: find the errors that matter in text logs or exported Windows events.

Similar messages are grouped ("Login failed for user 4711" and "... user 4712" are
the same problem), so a support team sees the 10 real problems instead of 5,000 lines.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .tables import read_table

LINE = re.compile(
    r"^(?P<ts>\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2})\S*\s+"
    r"\[?(?P<level>CRITICAL|FATAL|ERROR|ERR|WARNING|WARN|INFO|DEBUG)\]?\s+"
    r"(?:(?P<source>[\w.\-/]+):\s+)?(?P<msg>.*)$",
    re.IGNORECASE,
)
LEVELS = {
    "critical": "KRITISCH", "fatal": "KRITISCH", "kritisch": "KRITISCH",
    "error": "FEHLER", "err": "FEHLER", "fehler": "FEHLER",
    "warning": "WARNUNG", "warn": "WARNUNG", "warnung": "WARNUNG",
    "info": "INFO", "information": "INFO", "informationen": "INFO", "debug": "INFO",
}
PROBLEM_LEVELS = ("KRITISCH", "FEHLER")

# Replace changing parts so similar messages land in the same group.
NOISE = [
    (re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I), "<GUID>"),
    (re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b"), "<IP>"),
    (re.compile(r"\b0x[0-9a-f]+\b", re.I), "<HEX>"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "<EMAIL>"),
    (re.compile(r"\d+"), "<N>"),
]


@dataclass
class Entry:
    time: datetime | None
    level: str
    source: str
    message: str


def pattern_of(message: str) -> str:
    for regex, placeholder in NOISE:
        message = regex.sub(placeholder, message)
    return message.strip()[:160]


def parse_text_log(path: Path) -> list[Entry]:
    entries = []
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = LINE.match(raw.strip())
        if not m:
            continue
        entries.append(Entry(
            time=datetime.fromisoformat(m["ts"].replace("T", " ")),
            level=LEVELS[m["level"].lower()],
            source=m["source"] or path.stem,
            message=m["msg"],
        ))
    return entries


def parse_event_csv(path: Path) -> list[Entry]:
    """CSV from Get-ErrorReport.ps1 or `Get-WinEvent | Export-Csv` (German or English Windows)."""
    entries = []
    for row in read_table(path):
        level = LEVELS.get(row.get("LevelDisplayName", "").lower(), "INFO")
        ts = row.get("TimeCreated", "")
        entries.append(Entry(
            time=_parse_time(ts),
            level=level,
            source=row.get("ProviderName", "") or "Windows",
            message=f"[{row.get('Id', '?')}] {row.get('Message', '').splitlines()[0] if row.get('Message') else ''}",
        ))
    return entries


def _parse_time(value: str) -> datetime | None:
    for fmt in ("%d.%m.%Y %H:%M:%S", "%m/%d/%Y %I:%M:%S %p", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(value.strip(), fmt)
        except ValueError:
            pass
    return None


def load(paths: list[str]) -> list[Entry]:
    entries = []
    for p in map(Path, paths):
        entries += parse_event_csv(p) if p.suffix.lower() == ".csv" else parse_text_log(p)
    return entries


def build_report(entries: list[Entry], top: int = 10) -> str:
    if not entries:
        return "# Fehlerbericht\n\nKeine auswertbaren Logzeilen gefunden.\n"

    times = [e.time for e in entries if e.time]
    levels = Counter(e.level for e in entries)
    groups: dict[tuple[str, str], list[Entry]] = defaultdict(list)
    for e in entries:
        if e.level in PROBLEM_LEVELS:
            groups[(e.source, pattern_of(e.message))].append(e)
    ranked = sorted(groups.items(), key=lambda kv: len(kv[1]), reverse=True)

    out = ["# Fehlerbericht", ""]
    if times:
        out.append(f"**Zeitraum:** {min(times):%d.%m.%Y %H:%M} – {max(times):%d.%m.%Y %H:%M}  ")
    out.append(f"**Zeilen ausgewertet:** {len(entries)}  ")
    out.append("**Nach Schweregrad:** " + ", ".join(
        f"{lvl} {levels[lvl]}" for lvl in ("KRITISCH", "FEHLER", "WARNUNG", "INFO") if levels[lvl]))
    out += ["", f"## Top {min(top, len(ranked))} Probleme", ""]
    if not ranked:
        out.append("Keine Fehler oder kritischen Ereignisse. 👍")
    else:
        out += ["| # | Anzahl | Quelle | Meldung (Muster) | Zuletzt |", "|---|---|---|---|---|"]
        for i, ((source, pattern), items) in enumerate(ranked[:top], start=1):
            last = max((e.time for e in items if e.time), default=None)
            last_s = f"{last:%d.%m. %H:%M}" if last else "–"
            out.append(f"| {i} | {len(items)} | {source} | {pattern.replace('|', '/')} | {last_s} |")
    return "\n".join(out) + "\n"


def run(paths: list[str], output: str | None, top: int) -> int:
    report = build_report(load(paths), top)
    if output:
        Path(output).parent.mkdir(parents=True, exist_ok=True)
        Path(output).write_text(report, encoding="utf-8")
        print(f"✅ Bericht gespeichert: {output}")
    else:
        print(report)
    return 0
