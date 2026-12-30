"""Verschickt Push-Benachrichtigungen für neue Konzerte über ntfy.sh.

ntfy.sh braucht keinen Account: App installieren (iOS/Android), Topic
abonnieren, fertig. Doku: https://docs.ntfy.sh/
"""

from __future__ import annotations

import os
import sys
import time

import requests

from sources.base import Event


def send_new_event_notifications(events: list[Event]) -> list[Event]:
    """Verschickt einen Push pro Show und gibt die Events zurück, bei denen es klappte."""
    topic = os.environ.get("NTFY_TOPIC")
    if not topic:
        raise RuntimeError("NTFY_TOPIC ist nicht gesetzt (env var fehlt).")

    shows: dict[tuple[str, str], list[Event]] = {}
    for event in events:
        shows.setdefault((event.artist, event.venue), []).append(event)

    sent: list[Event] = []
    for i, dates in enumerate(shows.values()):
        event = dates[0]
        try:
            _send_one(topic, dates)
            sent.extend(dates)
        except Exception as exc:  # noqa: BLE001 -- ein fehlgeschlagener Push darf den Rest nicht killen
            print(f"[WARN] Push fehlgeschlagen für '{event.artist}': {exc}", file=sys.stderr)

        # Kleine Pause, um ntfy.sh's Ratenlimit nicht zu triggern (v.a. beim ersten Lauf
        # mit vielen neuen Events auf einmal).
        if i < len(shows) - 1:
            time.sleep(1.5)

    return sent


def send_warning(text: str) -> None:
    """Meldet Probleme mit dem Tracker selbst, z.B. eine ausgefallene Quelle."""
    _post(os.environ["NTFY_TOPIC"], text, {"Title": "Konzert-Tracker: Problem", "Tags": "warning"})


def _send_one(topic: str, dates: list[Event]) -> None:
    event = dates[0]
    date_display = ", ".join(_format_date(e.date) for e in dates)
    body = f"{event.artist} – {date_display}, {event.venue}"

    headers = {
        "Title": "Neues Konzert in Koeln!",
        "Tags": "musical_note",
    }
    if event.url:
        headers["Click"] = event.url

    _post(topic, body, headers)


def _format_date(date: str) -> str:
    if not date:
        return "Datum unbekannt"
    year, month, day = date[:10].split("-")
    return f"{day}.{month}.{year}"


def _post(topic: str, body: str, headers: dict[str, str]) -> None:
    if os.environ.get("DRY_RUN"):
        print(f"[DRY RUN] {headers['Title']} | {body}")
        return

    resp = requests.post(
        f"https://ntfy.sh/{topic}",
        data=body.encode("utf-8"),
        headers=headers,
        timeout=10,
    )
    resp.raise_for_status()
