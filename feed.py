"""Schreibt neu.json: was in den letzten Tagen neu war, plus Probleme mit Quellen.

Die Datenbank der Dennis-App liest die Datei über GitHub Pages und verschickt daraus
die Pushes. Sie merkt sich selbst, was schon gemeldet wurde.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path

FEED_PATH = Path(__file__).parent / "neu.json"
KEEP = timedelta(days=4)


def write(events: list[dict], warnings: list[str], now: str) -> None:
    cutoff = (datetime.fromisoformat(now) - KEEP).isoformat()
    old = json.loads(FEED_PATH.read_text(encoding="utf-8")) if FEED_PATH.exists() else {}

    problems = [p for p in old.get("probleme", []) if p["am"] >= cutoff]
    problems += [{"am": now, "text": w} for w in warnings]

    concerts = [
        {
            "id": e["id"],
            "am": e["added_at"],
            "t": e["artist"],
            "k": e["date"][:10],
            "o": "" if e["venue"] in ("Cologne", "Köln") else e["venue"],
        }
        for e in events
        if (e.get("added_at") or "") >= cutoff and not e.get("moved_up")
    ]
    # Reines ASCII, damit beim Abholen nichts an der Kodierung scheitern kann.
    FEED_PATH.write_text(
        json.dumps({"stand": now, "konzerte": concerts, "probleme": problems}, indent=1),
        encoding="utf-8",
    )
