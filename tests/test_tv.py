"""Kleine Proben für tv.py, ohne Netz"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import tv

T = datetime(2027, 1, 2, 18, 0, tzinfo=timezone.utc)


def e(t, sender, anb, minuten=0, dauer=150, w="NHL", s="eishockey"):
    a = T + timedelta(minutes=minuten)
    return tv.eintrag(a, a + timedelta(minutes=dauer) if dauer else None, s, w, t, sender, anb)


def test_titel():
    assert tv.titel_teilen("Live PL: FC Arsenal - Ipswich Town, 19. Spieltag", "", "") == ("Premier League", "FC Arsenal - Ipswich Town, 19. Spieltag")
    assert tv.titel_teilen("LIVE Neom SC - Al-Ahli, Saudi Pro League (17. Spieltag)", "", "") == ("Saudi Pro League (17. Spieltag)", "Neom SC - Al-Ahli")
    assert tv.titel_teilen("Darts Live - WM", "Finale, WM 2027", "")[1] == "Finale, WM 2027"


def test_heim_zuerst():
    assert tv.heimzuerst("Edmonton Oilers @ Detroit Red Wings") == "Detroit Red Wings - Edmonton Oilers"
    assert tv.heimzuerst("Toulouse v Angers SCO") == "Toulouse - Angers SCO"


def test_gleiche_uebertragung():
    l = tv.buendeln([e("Edmonton Oilers @ Detroit Red Wings", "Sky Sport Mix", "wow"), e("Detroit Red Wings v Edmonton Oilers", "DAZN", "dazn", 5, 0), e("Boston Bruins v Buffalo Sabres", "DAZN", "dazn", 0, 0)])
    assert len(l) == 2
    assert sorted(len(x["c"]) for x in l) == [1, 2]


def test_spaeter_einstieg():
    assert len(tv.buendeln([e("A-Stadt - B-Dorf", "Sky Sport 1", "wow"), e("A-Stadt - B-Dorf", "Sky Sport Top Event", "wow", 95, 55)])) == 1


def test_sportart():
    assert tv.sportart("NFL") == "football"
    assert tv.sportart("NCAA Iowa - Texas - CFP Quarter Final") == "football"
    assert tv.sportart("FIS Skispringen Weltcup") == "wintersport"
    assert tv.sportart("Alsco Handball Bundesliga Frauen") == "handball"
    assert tv.sportart("Copa del Rey Rayo Majadahonda - Atlético de Madrid", "FUßBALL") == "fussball"
    assert tv.sportart("PENNY DEL") == "eishockey"


def test_extrapass():
    f = lambda w, t, s: tv.extrapass({"w": w, "t": t, "s": s})
    assert f("NHL", "Boston Bruins - Buffalo Sabres", "eishockey") and f("NFL", "RedZone", "football") and f("SLB", "London Lions - Sheffield Sharks", "basketball")
    assert f("NCAA", "Iowa - Texas", "football")
    assert f("National League", "ZSC Lions - SC Bern", "eishockey")
    assert not f("National League", "York City - Halifax", "fussball")
    assert not f("Serie A", "Inter - Elversberg", "fussball") and not f("Darts WM", "Finale", "darts")


import prime  # noqa: E402

H = datetime(2027, 1, 1, tzinfo=tv.BERLIN)
CL = "<ul><li><p>8. September 2026, 21:00 Uhr: Borussia Dortmund - FC Villarreal 3:2</p></li><li>19. Januar 2027, 21:00 Uhr: <a>Aston Villa - Borussia Dortmund</a></li><li>09.12.2026</li></ul>"


def test_prime_listen():
    assert [(x["k"], x["z"], x["t"]) for x in prime.champions_league(CL)] == [("2026-09-08", "21:00", "Borussia Dortmund - FC Villarreal"), ("2027-01-19", "21:00", "Aston Villa - Borussia Dortmund")]


def test_prime_fest():
    f = {x["t"] + x["k"]: x for x in prime.fest()}
    assert f["Toronto Raptors - Minnesota Timberwolves2027-01-08"]["z"] == "01:30"
    assert f["San Antonio Spurs - New Orleans Pelicans2027-01-14"]["z"] == "20:00"
    assert f["New Orleans Pelicans - San Antonio Spurs2027-01-17"]["z"] == "16:30"
    assert f["Detroit Pistons - San Antonio Spurs2027-03-27"]["z"] == "20:00"  # dort schon Sommerzeit, hier noch nicht
    for k, z in (("Atlanta Hawks - San Antonio Spurs2027-01-10", "21:00"), ("San Antonio Spurs - Denver Nuggets2027-02-28", "19:00"), ("New York Knicks - Boston Celtics2027-03-14", "17:00"), ("Houston Rockets - Los Angeles Lakers2027-03-28", "21:00"), ("Philadelphia 76ers - Atlanta Hawks2027-04-04", "19:00")):
        assert f[k]["z"] == z


def test_prime_ausfall(monkeypatch):
    def kaputt(*a, **k):
        raise ValueError("weg")
    monkeypatch.setattr(tv, "netz", kaputt)
    p = []
    l = prime.prime(H, [x for x in prime.champions_league(CL)], p)
    assert p == ["Prime Video"] and len(l) == 2
