"""Merkt sich, ob die Quellen noch liefern, und warnt bei einem Ausfall einmalig."""

from __future__ import annotations

import json
from pathlib import Path

STATUS_PATH = Path(__file__).parent / "status.json"

FAILURES_BEFORE_WARNING = 2  # einzelne Aussetzer ignorieren
MIN_SHARE_OF_LAST = 0.5  # weniger als die Hälfte vom letzten Mal gilt als Ausfall


def load() -> dict:
    if not STATUS_PATH.exists():
        return {}
    return json.loads(STATUS_PATH.read_text(encoding="utf-8"))


def save(status: dict) -> None:
    STATUS_PATH.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")


def update(status: dict, source: str, count: int, error: str | None, now: str) -> str | None:
    """Aktualisiert den Status einer Quelle. Gibt einen Warntext zurück, falls fällig."""
    entry = status.setdefault(source, {"last_ok": None, "count": 0, "failures": 0})

    if error is None and count == 0:
        error = "keine Konzerte geliefert"
    elif error is None and count < entry["count"] * MIN_SHARE_OF_LAST:
        error = f"nur noch {count} statt {entry['count']} Termine"

    if error is None:
        entry.update(last_ok=now, count=count, failures=0)
        return None

    entry["failures"] += 1
    if entry["failures"] == FAILURES_BEFORE_WARNING:
        return f"{source.capitalize()} liefert nicht richtig: {error}"
    return None
