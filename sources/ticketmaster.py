"""Fragt die offizielle Ticketmaster Discovery API nach Musik-Events in Köln ab.

Doku: https://developer.ticketmaster.com/products-and-docs/apis/discovery-api/v2/
"""

from __future__ import annotations

import os

import requests

from .base import Event

API_URL = "https://app.ticketmaster.com/discovery/v2/events.json"

# Ticketmaster listet manche Konzerte zusätzlich als eigene "Paket"-Events
# (VIP, Meet & Greet, Soundcheck, ...). Die wollen wir nicht als separate
# Konzerte werten -- nur die reguläre Hauptshow zählt.
PACKAGE_KEYWORDS = [
    "vip package",
    "vip-package",
    "meet & greet",
    "meet and greet",
    "soundcheck",
    "fan package",
    "premium package",
    "platinum",
    "hospitality",
    "experience package",
]


def fetch(city: str = "Cologne") -> list[Event]:
    api_key = os.environ.get("TICKETMASTER_API_KEY")
    if not api_key:
        raise RuntimeError("TICKETMASTER_API_KEY ist nicht gesetzt (env var fehlt).")

    events: list[Event] = []
    page = 0

    while True:
        params = {
            "apikey": api_key,
            "city": city,
            "countryCode": "DE",
            "classificationName": "Music",
            "size": 200,
            "page": page,
        }
        resp = requests.get(API_URL, params=params, timeout=20)
        resp.raise_for_status()
        data = resp.json()

        page_events = data.get("_embedded", {}).get("events", [])
        for raw in page_events:
            if _is_package_event(raw):
                continue
            events.append(_parse_event(raw, city))

        page_info = data.get("page", {})
        if page >= page_info.get("totalPages", 1) - 1:
            break
        page += 1

    return events


def _is_package_event(raw: dict) -> bool:
    return is_package_name(raw.get("name", ""))


def is_package_name(name: str) -> bool:
    name = name.lower()
    return any(keyword in name for keyword in PACKAGE_KEYWORDS)


def _parse_event(raw: dict, fallback_city: str) -> Event:
    artist = raw.get("name", "Unbekannter Act")

    date_info = raw.get("dates", {}).get("start", {})
    date = date_info.get("dateTime") or date_info.get("localDate") or ""

    venue_name = fallback_city
    venues = raw.get("_embedded", {}).get("venues", [])
    if venues:
        venue_name = venues[0].get("name", fallback_city)

    return Event(
        artist=artist,
        date=date,
        venue=venue_name,
        city=fallback_city,
        source="ticketmaster",
        url=raw.get("url"),
        image_url=_pick_image(raw.get("images", [])),
    )


def _pick_image(images: list[dict]) -> str | None:
    if not images:
        return None
    # Bevorzugt ein mittelgroßes 16:9-Bild fürs Thumbnail; sonst irgendeins nehmen.
    for img in images:
        if img.get("ratio") == "16_9" and 300 <= img.get("width", 0) <= 800:
            return img.get("url")
    return images[0].get("url")
