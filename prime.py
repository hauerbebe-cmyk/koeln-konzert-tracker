"""Prime Video in Deutschland: was dort live läuft und im normalen Prime-Abo steckt.

Prime hat kein öffentliches Sendeverzeichnis. Deshalb:
  NBA                  Amazons Saisonliste plus die Zusatzspiele für Europa, unten fest eingetragen bis zum Ende der Hauptrunde (9.4.2027).
                       Play-in, Play-offs und Eastern Conference Finals kommen dazu, sobald die Paarungen stehen
  Champions League     das Dienstagsspiel aus der Übersicht von ran
  Wimbledon            fester Termin, Rechte laufen bis einschließlich 2027
"""
from __future__ import annotations

import re
import sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup

import tv

NY = ZoneInfo("America/New_York")
SENDER = ("Prime Video", "prime")
URL_CL = "https://ran.joyn.de/sports/fussball/champions-league/champions-league-live-bei-amazon-prime-video-diese-duelle-werden-im-livestream-uebertragen-74966"
MONATE = {m: i for i, m in enumerate("Januar Februar März April Mai Juni Juli August September Oktober November Dezember".split(), 1)}
TEAMS = {t.split()[-1] if not t.endswith("Trail Blazers") else "Blazers": t for t in (
    "Atlanta Hawks", "Boston Celtics", "Brooklyn Nets", "Charlotte Hornets", "Chicago Bulls", "Cleveland Cavaliers", "Dallas Mavericks", "Denver Nuggets",
    "Detroit Pistons", "Golden State Warriors", "Houston Rockets", "Indiana Pacers", "Los Angeles Clippers", "Los Angeles Lakers", "Memphis Grizzlies", "Miami Heat",
    "Milwaukee Bucks", "Minnesota Timberwolves", "New Orleans Pelicans", "New York Knicks", "Oklahoma City Thunder", "Orlando Magic", "Philadelphia 76ers", "Phoenix Suns",
    "Portland Trail Blazers", "Sacramento Kings", "San Antonio Spurs", "Toronto Raptors", "Utah Jazz", "Washington Wizards")}

# Monat-Tag, Uhrzeit in New York, Gast, Heim
NBA_2027 = """
01-07 19:30 Timberwolves Raptors
01-07 22:00 Celtics Lakers
01-10 15:00 Spurs Hawks
01-14 14:00 Pelicans Spurs
01-17 10:30 Spurs Pelicans
01-21 19:30 76ers Celtics
01-21 22:00 Lakers Warriors
01-24 15:30 Blazers Spurs
01-28 19:00 Hawks Knicks
01-28 21:30 Heat Bucks
01-30 12:30 76ers Heat
02-04 19:30 Celtics Hornets
02-04 22:00 Mavericks Nuggets
02-05 19:00 Pistons 76ers
02-05 21:30 Pacers Thunder
02-06 15:00 Heat Timberwolves
02-06 17:30 Blazers Grizzlies
02-11 19:00 Knicks 76ers
02-11 21:30 Spurs Thunder
02-12 20:00 Timberwolves Celtics
02-13 15:00 Mavericks Hornets
02-13 17:30 76ers Thunder
02-18 19:30 Spurs Timberwolves
02-18 22:00 Rockets Lakers
02-25 19:30 Thunder Knicks
02-25 22:00 Mavericks Warriors
02-27 15:00 Wizards Jazz
02-27 17:30 Thunder Pistons
02-28 13:00 Nuggets Spurs
03-04 19:00 Lakers 76ers
03-04 21:30 Knicks Mavericks
03-06 15:00 Pacers Heat
03-06 17:30 Hawks Cavaliers
03-07 13:00 76ers Celtics
03-11 19:30 76ers Spurs
03-11 22:00 Knicks Lakers
03-12 19:30 Thunder Celtics
03-12 22:00 Warriors Nuggets
03-13 15:00 Magic Hawks
03-13 17:30 Pacers Rockets
03-14 12:00 Celtics Knicks
03-14 14:30 Spurs Thunder
03-20 13:00 Wizards Knicks
03-27 15:00 Spurs Pistons
03-28 15:00 Lakers Rockets
04-01 19:00 Celtics Cavaliers
04-01 21:30 Lakers Thunder
04-02 19:30 Warriors Timberwolves
04-02 22:00 Nuggets Suns
04-04 13:00 Hawks 76ers
04-08 19:00 76ers Heat
04-08 21:30 Warriors Thunder
04-09 19:00 Pistons Knicks
04-09 21:30 Nuggets Spurs
"""


def e(start: datetime, sport: str, w: str, t: str, ende: datetime | None = None) -> dict:
    return tv.eintrag(start, ende, sport, w, t, *SENDER)


def fest() -> list[dict]:
    out = []
    for z in NBA_2027.split("\n"):
        if z:
            tag, uhr, gast, heim = z.split()
            out.append(e(datetime.fromisoformat(f"2027-{tag}T{uhr}").replace(tzinfo=NY), "basketball", "NBA", f"{TEAMS[heim]} - {TEAMS[gast]}"))
    for i in range(14):
        d = datetime(2027, 6, 28, 12, 0, tzinfo=tv.BERLIN) + timedelta(days=i)
        out.append(e(d, "tennis", "Wimbledon", {12: "Finale der Frauen", 13: "Finale der Männer"}.get(i, f"Tag {i + 1}"), d.replace(hour=22)))
    return out


def champions_league(html: str) -> list[dict]:
    out = {}
    for li in BeautifulSoup(html, "html.parser").find_all("li"):
        m = re.match(r"(\d+)\. (\w+) (20\d\d), (\d\d):(\d\d) Uhr: (.{3,80}?)(?: \d+:\d+.*)?$", tv.sauber(li.get_text(" ")))
        if m and m[2] in MONATE:
            x = e(datetime(int(m[3]), MONATE[m[2]], int(m[1]), int(m[4]), int(m[5]), tzinfo=tv.BERLIN), "fussball", "Champions League", m[6])
            out[x["ts"]] = x
    if not out:
        raise ValueError("Champions-League-Übersicht sieht anders aus")
    return list(out.values())


def prime(heute: datetime, alt: list[dict], probleme: list[str]) -> list[dict]:
    """Fällt die Übersicht aus, bleiben die Spiele vom letzten Lauf stehen, die festen Termine stimmen immer."""
    l = fest()
    try:
        l += champions_league(tv.netz(URL_CL).text)
    except Exception as x:
        print(f"Prime Video, Champions League: FEHLER {x!r}", file=sys.stderr)
        probleme.append(SENDER[0])
        l += [q for q in alt if q["w"] == "Champions League"]
    return [x for x in l if heute.timestamp() <= x["ts"] < (heute + timedelta(days=tv.TAGE)).timestamp()]
