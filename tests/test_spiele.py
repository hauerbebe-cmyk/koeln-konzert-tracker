"""Aufruf: python -m pytest"""

import sys
from datetime import date
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).parent.parent))

import spiele


def seite(*zeilen, kopf="2026/2027"):
    return kopf + "<table>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in z) + "</tr>" for z in zeilen) + "</table>"


def ol(r, wann, a, b, erg=None):
    return {"group": {"groupOrderID": r}, "matchDateTime": wann, "matchIsFinished": bool(erg),
            "team1": {"teamName": a, "teamId": len(a)}, "team2": {"teamName": b, "teamId": len(b)},
            "matchResults": [{"resultName": "Halbzeit", "pointsTeam1": 0, "pointsTeam2": 0},
                             {"resultName": "Endergebnis", "pointsTeam1": erg[0], "pointsTeam2": erg[1]}] if erg else []}


def test_tabelle_liest_zeiten_und_ergebnisse():
    z = spiele.tabelle(seite(["ST", "Datum", "x", "y"], ["37", "31.12.2026 13:00", "Köln : Bremerhaven", "-:-"],
                             ["28", "20.12.2026 14:00", "Köln : Mannheim", "2:1 (n.V.)"], ["05.02.2027 00:00", "A : B", "-:-"]))
    assert [(x["r"], x["k"], x["z"], x["erg"]) for x in z] == [
        (37, "2026-12-31", "13:00", ""), (28, "2026-12-20", "14:00", "2:1 (n.V.)"), (None, "2027-02-05", "", "")]


def test_spanne():
    assert spiele.spanne("2027-02-27") == ("2027-02-26", "2027-02-28")  # Samstag
    assert spiele.spanne("2027-02-28") == ("2027-02-26", "2027-02-28")  # Sonntag
    assert spiele.spanne("2027-03-02") == ("2027-03-02", "2027-03-04")  # Dienstag
    assert spiele.spanne("2027-03-03") == ("2027-03-02", "2027-03-04")  # Mittwoch


@pytest.fixture
def netz(monkeypatch):
    """Zwei Drittligisten, der Rest fehlt. Spieltag 1 terminiert, 2 und 3 offen."""
    liga = [ol(1, "2027-01-23T14:00:00", "Fortuna Köln", "Aue", None), ol(1, "2027-01-23T14:00:00", "Verl", "Viktoria Köln"),
            ol(2, "2027-01-30T14:00:00", "Fortuna Köln", "Viktoria Köln"), ol(3, "2027-02-06T14:00:00", "Ulm", "Fortuna Köln")]
    gleich = [["30.01.2027 14:00", f"{n} : {n}2", "-:-"] for n in "abcd"]
    seiten = {
        "openligadb.de/getmatchdata/bl3": liga,
        "team_id-10152": seite(["1", "22.01.2027 19:00", "SC Fortuna Köln : Aue", "-:-"], ["2", "30.01.2027 14:00", "SC Fortuna Köln : Vikt. Köln", "-:-"]),
        "team_id-7099": seite(["1", "24.01.2027 13:30", "Verl : Vikt. Köln", "-:-"], ["2", "30.01.2027 14:00", "SC Fortuna Köln : Vikt. Köln", "-:-"]),
        "team_id-9189": seite(["18", "10.01.2027 17:00", "RheinStars Köln : Tübingen", "-:-"]),
        "matchday-1.": seite(["22.01.2027 19:00", "a : b", "-:-"], *gleich),
        "matchday-2.": seite(*gleich),
    }

    class A:
        def __init__(self, x): self.text, self._x = x, x
        def json(self): return self._x

    aufrufe = []

    def hole(url):
        aufrufe.append(url)
        for k, x in seiten.items():
            if k in url:
                return A(x)
        raise requests.ConnectionError(url)

    monkeypatch.setattr(spiele, "hole", hole)
    return seiten, aufrufe


def test_sammeln(netz):
    seiten, aufrufe = netz
    d = spiele.sammle(date(2027, 1, 1), {})
    s = {(x["r"], x["v"][0]): x for x in d["spiele"]}
    assert (s[1, "for"]["k"], s[1, "for"]["z"], s[1, "for"]["fest"]) == ("2027-01-22", "19:00", True)  # verlegt
    derby = s[2, "for"]
    assert derby["v"] == ["for", "vik"] and derby["heim"] == "for" and derby["o"] == "Südstadion"
    assert not derby["fest"] and (derby["ab"], derby["bis"]) == ("2027-01-29", "2027-01-31")
    assert not s[3, "for"]["fest"]  # nach dem ersten offenen Spieltag sind alle späteren offen
    assert s[18, "rsk"]["g"] == "Tigers Tübingen" and s[18, "rsk"]["fest"]
    assert d["fest"]["bl3"] == [1] and "1. FC Köln" in d["probleme"]
    # zweiter Lauf: feste Spieltage werden nicht nochmal geholt, Ausfall behält den alten Stand
    aufrufe.clear()
    del seiten["openligadb.de/getmatchdata/bl3"], seiten["team_id-9189"]
    seiten["team_id-7099"] = seite(["1", "25.01.2027 18:00", "Verl : Vikt. Köln", "-:-"])
    e = spiele.sammle(date(2027, 1, 2), d)
    assert not any("matchday-1." in u for u in aufrufe)
    assert [x["id"] for x in e["spiele"]] and {x["id"] for x in e["spiele"]} == {x["id"] for x in d["spiele"]}
    assert next(x for x in e["spiele"] if x["v"] == ["vik"])["k"] == "2027-01-25"
    assert next(x for x in e["spiele"] if x["r"] == 2)["heim"] == "for"
