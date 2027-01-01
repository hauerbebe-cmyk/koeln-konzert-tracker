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
    assert f("National League", "ZSC Lions - SC Bern", "eishockey")
    assert not f("National League", "York City - Halifax", "fussball")
    assert not f("Serie A", "Inter - Elversberg", "fussball") and not f("NCAA", "Iowa - Texas", "football") and not f("Darts WM", "Finale", "darts")
