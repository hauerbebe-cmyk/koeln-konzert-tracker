"""Fragt Eventim über die inoffizielle 'pyventim'-Bibliothek nach Konzerten in Köln ab.

Eventim bietet keine offizielle Public API. pyventim nutzt undokumentierte
JSON-Endpunkte der Eventim-Website und kann sich jederzeit ohne Vorwarnung
ändern -- prüfe bei Fehlern zuerst, ob sich die pyventim-API geändert hat:
https://pypi.org/project/pyventim/

Hinweis: Ein Treffer ("product group") ist eine ganze Tour. Deren start_date ist
der nächste Termin in IRGENDEINER Stadt, also nicht das Köln-Datum! Die echten
Köln-Termine stehen in product_group.products (maximal die nächsten zwei).

Gesucht wird mit dem Stadtfilter der API, nicht mit dem Suchwort "Köln": Eventim
führt die Stadt in der englischen Fassung als "Cologne". Das Suchwort fand deshalb
nur Shows, bei denen "Köln" im Text steht, und ganze Hallen fehlten (Live Music
Hall, Luxor, RheinEnergieStadion).
"""

from __future__ import annotations

import sys
import time
from datetime import date, timedelta

from .base import Event

TARGET_CITY = "Köln"
API_CITY = "Cologne"  # so heißt Köln in der englischen Fassung, die pyventim abfragt
CITY_NAMES = {"köln", "cologne"}
MAX_PRODUCTS_PER_GROUP = 2  # mehr Tickets liefert die Eventim-Suche pro Show nicht
MAX_PAGES = 60  # reine Notbremse, aktuell sind es rund 15 Seiten
MAX_FOLLOW_UPS = 40  # Notbremse pro Show
PAUSE = 0.15  # Sekunden zwischen den Nachfragen

# Hochzählen, wenn die Suche deutlich mehr findet als vorher. Beim ersten Lauf danach
# übernimmt main.py den Schwung still, statt alles als neu zu melden.
COVERAGE = 2


def fetch(city: str = TARGET_CITY) -> list[Event]:
    groups = list(_search())
    events: list[Event] = []

    for group in groups:
        found = events_from_group(group, city)
        if found and len(group.products or []) >= MAX_PRODUCTS_PER_GROUP:
            found = _with_later_dates(group, found, city)
        events.extend(found)

    print(
        f"[DEBUG eventim] {len(groups)} Shows, {len(events)} Termine in '{city}'.",
        file=sys.stderr,
    )
    return events


def _search(**filters: str):
    """Alle Shows in Köln. Ein Ausfall wirft einen Fehler, statt leer zu wirken."""
    from pyventim import EventimClient, EventimMarket
    from pyventim.models.public import EventimPublicProductGroup

    pages = EventimClient(EventimMarket.GERMANY).public_fetcher.paginate(
        endpoint="productGroups",
        page_limit=MAX_PAGES,
        extra_params={
            "sort": "DateAsc",
            "categories": "Concerts",
            "city_names": API_CITY,
            **filters,
        },
        raise_for_status=True,
    )
    for raw in pages:
        yield EventimPublicProductGroup(**raw)


def _with_later_dates(group, events: list[Event], city: str, search=None) -> list[Event]:
    """Holt die Köln-Termine nach, die hinter den ersten zwei Tickets versteckt sind."""
    search = search or _search
    by_id = {e.id: e for e in events}
    complete = False
    try:
        for _ in range(MAX_FOLLOW_UPS):
            last = max(e.date[:10] for e in by_id.values())
            time.sleep(PAUSE)
            match = next(
                (
                    g
                    for g in search(search_term=group.name, date_from=_next_day(last))
                    if g.product_group_id == group.product_group_id
                ),
                None,
            )
            later = [
                e for e in (events_from_group(match, city) if match else []) if e.date[:10] > last
            ]
            if not later:
                complete = True
                break
            by_id.update({e.id: e for e in later})
    except Exception as exc:  # noqa: BLE001 -- dann fehlen nur spätere Termine dieser Show
        print(f"[WARN] Eventim-Nachfrage fehlgeschlagen: {type(exc).__name__}", file=sys.stderr)

    for e in by_id.values():
        e.group_full = not complete
    return list(by_id.values())


def _next_day(day: str) -> str:
    return (date.fromisoformat(day) + timedelta(days=1)).isoformat()


def events_from_group(product_group, city: str = TARGET_CITY) -> list[Event]:
    products = product_group.products or []
    by_day: dict[tuple[str, str], Event] = {}

    for product in products:
        live = (product.type_attributes or {}).get("liveEntertainment") or {}
        location = live.get("location") or {}
        start = live.get("startDate")
        if not start or (location.get("city") or "").strip().lower() not in CITY_NAMES:
            continue
        if product.status == "Cancelled":
            continue

        event = Event(
            artist=product_group.name,
            date=start,
            venue=location.get("name") or city,
            city=city,
            source="eventim",
            url=product_group.link,
            image_url=product_group.image_url,
            group_id=str(product_group.product_group_id),
            group_full=len(products) >= MAX_PRODUCTS_PER_GROUP,
        )
        # VIP-Tickets und Nachmittags-/Abendshow am selben Tag nur einmal zählen.
        by_day.setdefault((start[:10], event.venue), event)

    return list(by_day.values())
