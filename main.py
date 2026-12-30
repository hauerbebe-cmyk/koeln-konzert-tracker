"""Köln Konzert Tracker -- Hauptskript.

Fragt alle konfigurierten Quellen ab, ermittelt neue Konzerte gegenüber dem
letzten Lauf und aktualisiert known_events.json, neu.json und die Übersichtsseite.
Die Pushes verschickt die Dennis-App aus neu.json.

Aufruf: python main.py
"""

from __future__ import annotations

import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import feed
import generate_page
import health
from dedupe import find_new_events, same_artist, split_series_dates
from sources import eventim, ticketmaster
from sources.base import Event
from sources.venues import gloria_theater, live_music_hall, palladium

KNOWN_EVENTS_PATH = Path(__file__).parent / "known_events.json"

# So lange bleiben vergangene Konzerte noch im Bestand (auf der Seite nie sichtbar).
KEEP_PAST = timedelta(days=30)

# Steht bei Ticketmaster als Halle, wenn keine angegeben ist.
NO_VENUE = ("Cologne", "Köln")

# Neue Venue? Hier eintragen -- Modul muss ein fetch() -> list[Event] haben.
VENUE_MODULES = [palladium, live_music_hall, gloria_theater]


def load_known_events() -> list[dict]:
    if not KNOWN_EVENTS_PATH.exists():
        return []
    return json.loads(KNOWN_EVENTS_PATH.read_text(encoding="utf-8"))


def save_known_events(events: list[dict]) -> None:
    KNOWN_EVENTS_PATH.write_text(
        json.dumps(events, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def collect_all_events(status: dict, now: str) -> tuple[list[Event], list[str]]:
    all_events: list[Event] = []
    warnings: list[str] = []

    for source_name, fetch_fn in [
        ("ticketmaster", ticketmaster.fetch),
        ("eventim", eventim.fetch),
    ]:
        events: list[Event] = []
        error = None
        try:
            events = fetch_fn()
        except Exception as exc:  # noqa: BLE001 -- eine Quelle darf den Rest nicht blockieren
            # Nur den Fehlertyp weitergeben: der Text kann die URL samt API-Key enthalten.
            code = getattr(getattr(exc, "response", None), "status_code", None)
            error = type(exc).__name__ + (f" (HTTP {code})" if code else "")
            print(f"[WARN] Quelle '{source_name}' fehlgeschlagen: {error}", file=sys.stderr)

        all_events.extend(events)
        warning = health.update(status, source_name, len(events), error, now)
        if warning:
            warnings.append(warning)

    for module in VENUE_MODULES:
        try:
            all_events.extend(module.fetch())
        except Exception as exc:  # noqa: BLE001
            print(f"[WARN] Venue-Modul '{module.__name__}' fehlgeschlagen: {exc}", file=sys.stderr)

    return all_events, warnings


def drop_outdated(known_events: list[dict], today: date) -> list[dict]:
    """Entfernt länger vergangene Konzerte und alte Paket-Einträge aus dem Bestand."""
    cutoff = (today - KEEP_PAST).isoformat()
    return [
        e for e in known_events
        if e["date"][:10] >= cutoff and not ticketmaster.is_package_name(e["artist"])
    ]


def fill_missing_venues(known_events: list[dict], fresh_events: list[Event]) -> None:
    """Ticketmaster nennt oft keine Halle. Kennt Eventim sie, wird sie nachgetragen."""
    by_day: dict[str, list[Event]] = {}
    for e in fresh_events:
        if e.venue not in NO_VENUE:
            by_day.setdefault(e.date[:10], []).append(e)
    for known in known_events:
        if known["venue"] in NO_VENUE:
            match = next(
                (e for e in by_day.get(known["date"][:10], []) if same_artist(e.artist, known["artist"])),
                None,
            )
            if match:
                known["venue"] = match.venue


def split_legacy(known_events: list[dict]) -> tuple[list[dict], dict[str, str]]:
    """Einmalige Umstellung: Eventim-Einträge ohne group_id haben falsche Daten.

    Sie fliegen raus. Ihre Titel (mit erstem Funddatum) bleiben für diesen Lauf
    bekannt, damit dieselben Shows nicht alle nochmal gemeldet werden.
    """
    keep: list[dict] = []
    titles: dict[str, str] = {}
    for e in known_events:
        if e["source"] == "eventim" and not e.get("group_id"):
            key = e["artist"].strip().lower()
            titles[key] = min(titles.get(key, e["added_at"]), e["added_at"])
        else:
            keep.append(e)
    return keep, titles


def main() -> None:
    now = datetime.now(timezone.utc).isoformat()
    today = datetime.now(ZoneInfo("Europe/Berlin")).date()

    status = health.load()
    fresh_events, warnings = collect_all_events(status, now)
    print(f"{len(fresh_events)} Termine aus allen Quellen abgerufen.")

    known_events = load_known_events()
    if any(e.source == "eventim" for e in fresh_events):
        known_events, legacy_titles = split_legacy(known_events)
    else:
        legacy_titles = {}
    known_events = drop_outdated(known_events, today)

    # Ob Eventim für eine Show schon das Maximum zeigt, kann sich ändern.
    full = {e.group_id: e.group_full for e in fresh_events if e.group_id}

    new_events = find_new_events(fresh_events, known_events)
    announce, silent = split_series_dates(new_events, known_events)

    # Findet die Suche seit einem Umbau plötzlich viel mehr, ist das nicht alles neu.
    if any(e.source == "eventim" for e in fresh_events):
        if status["eventim"].get("coverage", 1) < eventim.COVERAGE:
            silent += [e for e in announce if e.source == "eventim"]
            announce = [e for e in announce if e.source != "eventim"]
        status["eventim"]["coverage"] = eventim.COVERAGE

    migrated = [e for e in announce if e.source == "eventim" and e.artist.strip().lower() in legacy_titles]
    announce = [e for e in announce if e not in migrated]
    print(f"{len(announce)} davon sind neu, {len(silent)} nachgerückt, {len(migrated)} umgestellt.")

    for e in known_events:
        if e.get("group_id") in full:
            e["group_full"] = full[e["group_id"]]
    fill_missing_venues(known_events, fresh_events)

    updated_known = (
        known_events
        + [{**e.to_dict(), "added_at": legacy_titles[e.artist.strip().lower()]} for e in migrated]
        + [{**e.to_dict(), "added_at": now, "moved_up": True} for e in silent]
        + [{**e.to_dict(), "added_at": now} for e in announce]
    )
    save_known_events(updated_known)
    health.save(status)
    feed.write(updated_known, warnings, now)

    generate_page.generate(updated_known, status)
    print("index.html aktualisiert.")


if __name__ == "__main__":
    main()
