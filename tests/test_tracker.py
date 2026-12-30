"""Aufruf: python -m pytest"""

import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).parent.parent))

import health
import main
from dedupe import find_new_events, split_series_dates
from sources.base import Event
from sources import eventim
from sources.eventim import events_from_group


def product(date, city="Cologne", status="Available"):
    return NS(status=status, type_attributes={
        "liveEntertainment": {"startDate": date, "location": {"city": city, "name": "GLORIA"}}})


def group(*products):
    return NS(name="Show", link="x", image_url=None, product_group_id=1, products=list(products))


def ev(date, full=True, artist="Show"):
    return Event(artist, date, "GLORIA", "Köln", "eventim", group_id="1", group_full=full)


def test_nur_koeln_termine_einmal_pro_tag():
    g = group(product("2027-02-06T20:00", "Berlin"), product("2027-05-09T15:00"),
              product("2027-05-09T18:00"), product("2027-06-01T18:00", status="Cancelled"))
    assert [e.date for e in events_from_group(g)] == ["2027-05-09T15:00"]


def split(known, fresh):
    known = [e.to_dict() for e in known]
    return split_series_dates(find_new_events(fresh, known), known)


def test_nachgerueckter_termin_ist_still():
    announce, silent = split([ev("2027-01-01"), ev("2027-02-01")], [ev("2027-02-01"), ev("2027-03-01")])
    assert not announce and [e.date for e in silent] == ["2027-03-01"]


def test_echte_zusatztermine_werden_gemeldet():
    assert split([ev("2027-02-01", full=False)], [ev("2027-02-01"), ev("2027-03-01")])[0]
    assert split([ev("2027-01-01"), ev("2027-03-01")], [ev("2027-01-01"), ev("2027-02-01")])[0]


def test_mehrere_termine_im_selben_lauf():
    assert len(find_new_events([ev("2027-01-01"), ev("2027-02-01")], [])) == 2


def test_warnung_genau_einmal_pro_ausfall():
    status = {}
    assert health.update(status, "eventim", 100, None, "t0") is None
    results = [health.update(status, "eventim", 0, "Timeout", "t") for _ in range(4)]
    assert [bool(r) for r in results] == [False, True, False, False]
    assert status["eventim"]["last_ok"] == "t0"
    assert health.update(status, "eventim", 99, None, "t1") is None
    assert status["eventim"]["failures"] == 0
    health.update(status, "eventim", 10, None, "t2")
    assert status["eventim"]["failures"] == 1


def test_kompletter_lauf(tmp_path, monkeypatch, capsys):
    import generate_page
    monkeypatch.setattr(main, "KNOWN_EVENTS_PATH", tmp_path / "k.json")
    monkeypatch.setattr(health, "STATUS_PATH", tmp_path / "s.json")
    monkeypatch.setattr(main.feed, "FEED_PATH", tmp_path / "n.json")
    monkeypatch.setattr(generate_page, "OUTPUT_PATH", tmp_path / "i.html")
    tm = Event("TM Act", "2099-01-01", "Jaki", "Cologne", "ticketmaster")
    (tmp_path / "s.json").write_text(json.dumps(
        {"eventim": {"last_ok": None, "count": 0, "failures": 0, "coverage": eventim.COVERAGE}}))
    monkeypatch.setattr(main.ticketmaster, "fetch", lambda: [tm])
    monkeypatch.setattr(main.eventim, "fetch", lambda: [ev("2099-02-01"), ev("2099-03-01")])
    main.main()
    assert "3 davon sind neu" in capsys.readouterr().out
    main.main()
    assert "0 davon sind neu" in capsys.readouterr().out
    assert "Alle Konzerte" in (tmp_path / "i.html").read_text()

    def boom():
        raise RuntimeError("apikey=geheim")
    monkeypatch.setattr(main.ticketmaster, "fetch", boom)
    main.main(); main.main(); main.main()
    captured = capsys.readouterr()
    assert "geheim" not in captured.out + captured.err
    assert "liefert gerade nicht" in (tmp_path / "i.html").read_text()
    neu = json.loads((tmp_path / "n.json").read_text())
    assert len(neu["konzerte"]) == 3 and len(neu["probleme"]) == 1


def test_spaetere_termine_werden_nachgeholt(monkeypatch):
    monkeypatch.setattr(eventim, "PAUSE", 0)
    alle = ["2027-01-11", "2027-01-12", "2027-01-13", "2027-02-01", "2027-02-02"]

    def suche(search_term, date_from):
        rest = [product(d) for d in alle if d >= date_from][:2]
        return [group(*rest)] if rest else []

    g = group(product(alle[0]), product(alle[0]))  # Ticket und VIP-Paket am selben Tag
    events = eventim._with_later_dates(g, events_from_group(g), "Köln", suche)
    assert [e.date for e in events] == alle and not any(e.group_full for e in events)

    def kaputt(**_):
        raise RuntimeError
    events = eventim._with_later_dates(g, events_from_group(g), "Köln", kaputt)
    assert len(events) == 1 and events[0].group_full


def test_groessere_abdeckung_wird_still_uebernommen(tmp_path, monkeypatch):
    import generate_page
    monkeypatch.setattr(main, "KNOWN_EVENTS_PATH", tmp_path / "k.json")
    monkeypatch.setattr(health, "STATUS_PATH", tmp_path / "s.json")
    monkeypatch.setattr(main.feed, "FEED_PATH", tmp_path / "n.json")
    monkeypatch.setattr(generate_page, "OUTPUT_PATH", tmp_path / "i.html")
    tm = Event("Show", "2099-02-01", "Cologne", "Cologne", "ticketmaster")
    (tmp_path / "k.json").write_text(json.dumps([{**tm.to_dict(), "added_at": "2026-01-01T00:00:00+00:00"}]))
    monkeypatch.setattr(main.ticketmaster, "fetch", lambda: [tm])
    monkeypatch.setattr(main.eventim, "fetch", lambda: [ev("2099-02-01"), ev("2099-03-01", full=False)])
    main.main()
    gemeldet = lambda: [k["k"] for k in json.loads((tmp_path / "n.json").read_text())["konzerte"]]
    bekannt = json.loads((tmp_path / "k.json").read_text())
    assert [(e["date"], e["venue"]) for e in bekannt] == [("2099-02-01", "GLORIA"), ("2099-03-01", "GLORIA")]
    assert gemeldet() == []
    monkeypatch.setattr(main.eventim, "fetch", lambda: [ev("2099-03-01", full=False), ev("2099-04-01", full=False)])
    main.main()
    assert gemeldet() == ["2099-04-01"]
