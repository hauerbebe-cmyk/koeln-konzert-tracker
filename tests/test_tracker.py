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
    monkeypatch.setenv("DRY_RUN", "1")
    monkeypatch.setenv("NTFY_TOPIC", "t")
    tm = Event("TM Act", "2099-01-01", "Jaki", "Cologne", "ticketmaster")
    monkeypatch.setattr(main.ticketmaster, "fetch", lambda: [tm])
    monkeypatch.setattr(main.eventim, "fetch", lambda: [ev("2099-02-01"), ev("2099-03-01")])
    main.main()
    out = capsys.readouterr().out
    assert "Show – 01.02.2099, 01.03.2099, GLORIA" in out and "TM Act" in out
    main.main()
    assert "DRY RUN" not in capsys.readouterr().out
    assert "Alle Konzerte" in (tmp_path / "i.html").read_text()

    def boom():
        raise RuntimeError("apikey=geheim")
    monkeypatch.setattr(main.ticketmaster, "fetch", boom)
    main.main(); main.main(); main.main()
    captured = capsys.readouterr()
    assert captured.out.count("DRY RUN") == 1 and "geheim" not in captured.out + captured.err
    assert "liefert gerade nicht" in (tmp_path / "i.html").read_text()
    neu = json.loads((tmp_path / "n.json").read_text())
    assert len(neu["konzerte"]) == 3 and len(neu["probleme"]) == 1
