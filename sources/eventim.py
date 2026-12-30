"""Fragt Eventim über die inoffizielle 'pyventim'-Bibliothek nach Konzerten in Köln ab.

Eventim bietet keine offizielle Public API. pyventim nutzt undokumentierte
JSON-Endpunkte der Eventim-Website und kann sich jederzeit ohne Vorwarnung
ändern -- prüfe bei Fehlern zuerst, ob sich die pyventim-API geändert hat:
https://pypi.org/project/pyventim/

Hinweis: Ein Treffer ("product group") ist eine ganze Tour. Deren start_date ist
der nächste Termin in IRGENDEINER Stadt, also nicht das Köln-Datum! Die echten
Köln-Termine stehen in product_group.products (maximal die nächsten zwei).
"""

from __future__ import annotations

import sys

from .base import Event

TARGET_CITY = "Köln"
CITY_NAMES = {"köln", "cologne"}
MAX_PRODUCTS_PER_GROUP = 2  # mehr Termine liefert die Eventim-Suche pro Show nicht


def fetch(city: str = TARGET_CITY) -> list[Event]:
    from pyventim import EventimCategory, EventimClient, EventimMarket

    client = EventimClient(EventimMarket.GERMANY)
    events: list[Event] = []
    total_seen = 0

    for product_group in client.product_groups(
        categories=[EventimCategory.CONCERTS],
        search_term=city,
        page_limit=30,
        raise_for_status=True,  # sonst sähe ein Ausfall wie "keine Konzerte" aus
    ):
        total_seen += 1
        events.extend(events_from_group(product_group, city))

    print(
        f"[DEBUG eventim] {total_seen} Shows, {len(events)} Termine in '{city}'.",
        file=sys.stderr,
    )
    return events


def events_from_group(product_group, city: str = TARGET_CITY) -> list[Event]:
    products = product_group.products or []
    by_day: dict[tuple[str, str], Event] = {}

    for product in products:
        live = (product.type_attributes or {}).get("liveEntertainment") or {}
        location = live.get("location") or {}
        date = live.get("startDate")
        if not date or (location.get("city") or "").strip().lower() not in CITY_NAMES:
            continue
        if product.status == "Cancelled":
            continue

        event = Event(
            artist=product_group.name,
            date=date,
            venue=location.get("name") or city,
            city=city,
            source="eventim",
            url=product_group.link,
            image_url=product_group.image_url,
            group_id=str(product_group.product_group_id),
            group_full=len(products) >= MAX_PRODUCTS_PER_GROUP,
        )
        # VIP-Tickets und Nachmittags-/Abendshow am selben Tag nur einmal zählen.
        by_day.setdefault((date[:10], event.venue), event)

    return list(by_day.values())
