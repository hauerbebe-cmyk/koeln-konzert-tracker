"""Spielpläne der sechs Vereine für die Dennis-App -> spiele.json

Fußball und DEL: Grundgerüst von OpenLigaDB (volle Namen, Stadien), Termine und
Ergebnisse von hessenschau.de, weil Verlegungen dort schneller stehen. ProA nur von dort.

"fest": false heißt, dass die Liga die Uhrzeit noch nicht angesetzt hat. Erkennbar daran,
dass alle Spiele des Spieltags dieselbe Platzhalterzeit haben.
"""

from __future__ import annotations

import json
import re
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ZIEL = Path(__file__).parent / "spiele.json"
KOPF = {"User-Agent": "Mozilla/5.0 (privater Spielplan, wenige Abrufe am Tag)"}
HS = "https://www.hessenschau.de/sport/ergebnisse-tabellen/"
OL = "https://api.openligadb.de/getmatchdata/"

# Kürzel: (Name, Liga, OpenLigaDB-Liga, Name dort, hessenschau-Seite, Vereinsnummer dort, Heimspielstätte)
VEREINE = {
    "koe": ("1. FC Köln", "Bundesliga", "bl1", "1. FC Köln", "fussball-1bl100", 73, "RheinEnergieStadion"),
    "fck": ("1. FC Kaiserslautern", "2. Bundesliga", "bl2", "1. FC Kaiserslautern", "fussball-2bl100", 15, "Fritz-Walter-Stadion"),
    "vik": ("Viktoria Köln", "3. Liga", "bl3", "Viktoria Köln", "fussball-3bl100", 7099, "Sportpark Höhenberg"),
    "for": ("Fortuna Köln", "3. Liga", "bl3", "Fortuna Köln", "fussball-3bl100", 10152, "Südstadion"),
    "kec": ("Kölner Haie", "DEL", "del", "Kölner Haie", "eishockey-102", 67, "Lanxess Arena"),
    "rsk": ("RheinStars Köln", "ProA", None, None, "basketball-2bl100", 9189, ""),
}
# So heißen die eigenen Vereine in den Tabellen von hessenschau.de
KURZ = {"koe": "1. FC Köln", "fck": "K'lautern", "vik": "Vikt. Köln", "for": "SC Fortuna Köln", "kec": "Köln", "rsk": "RheinStars Köln"}
SCHOENER = {"VfL Kirchheim": "Kirchheim Knights", "Quakenbrück": "Artland Dragons", "Wolmirstedt": "SBB Baskets Wolmirstedt",
            "Bremerhaven": "Eisbären Bremerhaven", "Nürnberg": "Nürnberg Falcons", "Tübingen": "Tigers Tübingen", "Gießen": "Gießen 46ers"}
FUSSBALL = {"bl1", "bl2", "bl3"}
LETZTER = {"bl1": 34, "bl2": 34}  # der letzte Spieltag läuft immer zeitgleich und steht damit fest
PAUSE = 0.5


def saison(heute: date) -> int:
    return heute.year if heute.month >= 7 else heute.year - 1


def hole(url: str) -> requests.Response:
    r = requests.get(url, headers=KOPF, timeout=30)
    r.raise_for_status()
    time.sleep(PAUSE)
    return r


def tabelle(html: str) -> list[dict]:
    """Spielzeilen einer hessenschau-Seite: Spieltag (nur auf Vereinsseiten), Zeit, Teams, Ergebnis."""
    zeilen = []
    for tr in BeautifulSoup(html, "html.parser").find_all("tr"):
        z = [re.sub(r"\s+", " ", td.get_text(" ", strip=True)) for td in tr.find_all("td")]
        i = next((n for n, x in enumerate(z) if re.match(r"\d\d\.\d\d\.\d{4}", x)), None)
        if i is None or len(z) < i + 3 or " : " not in z[i + 1]:
            continue
        zeit = re.match(r"(\d\d)\.(\d\d)\.(\d{4})(?: (\d\d:\d\d))?", z[i])
        heim, gast = z[i + 1].split(" : ", 1)
        st = z[0] if i else ""
        zeilen.append({
            "r": int(st) if st.isdigit() else None,
            "k": f"{zeit[3]}-{zeit[2]}-{zeit[1]}",
            "z": "" if zeit[4] in (None, "00:00") else zeit[4],
            "heim": heim.strip(), "gast": gast.strip(),
            "erg": z[i + 2] if re.match(r"\d+:\d+", z[i + 2]) else "",
        })
    return zeilen


def saison_passt(html: str, jahr: int) -> bool:
    return f"{jahr}/{jahr + 1}" in html


def platzhalter(zeilen: list[dict]) -> bool:
    """Alle Spiele eines Spieltags zur selben Zeit: noch nicht terminiert."""
    return len(zeilen) > 3 and len({(x["k"], x["z"]) for x in zeilen}) == 1


def spanne(k: str) -> tuple[str, str]:
    """Zeitraum eines offenen Spieltags: Wochenende Fr-So, sonst Di-Do."""
    d = date.fromisoformat(k)
    ab = d - timedelta(days=(d.weekday() - 4) % 7) if d.weekday() >= 4 else d - timedelta(days=d.weekday() - 1)
    return ab.isoformat(), (ab + timedelta(days=2)).isoformat()


def ol_ergebnis(m: dict) -> str:
    if not m.get("matchIsFinished") or not m.get("matchResults"):
        return ""
    e = next((x for x in m["matchResults"] if x["resultName"] == "Endergebnis"), m["matchResults"][-1])
    return f"{e['pointsTeam1']}:{e['pointsTeam2']}"


def aus_openliga(v: str, liste: list[dict]) -> dict[int, dict]:
    name, liga, kuerzel, ol_name, *_ , heimort = VEREINE[v]
    spiele = {}
    for m in liste:
        a, b = m["team1"]["teamName"], m["team2"]["teamName"]
        if ol_name not in (a, b):
            continue
        r, heim = m["group"]["groupOrderID"], a == ol_name
        spiele[r] = {
            "id": f"{kuerzel}-{r}-{m['team1']['teamId']}", "v": [v], "l": liga, "r": r,
            "k": m["matchDateTime"][:10], "z": m["matchDateTime"][11:16],
            "h": a, "g": b, "heim": v if heim else "", "o": heimort if heim else "",
            "fest": True, "erg": ol_ergebnis(m),
        }
    return spiele


def aus_hessenschau(v: str, zeilen: list[dict]) -> dict[int, dict]:
    """Nur für Ligen ohne OpenLigaDB: Spiele direkt aus der Vereinsseite."""
    name, liga, *_, heimort = VEREINE[v]
    n = lambda t: name if t == KURZ[v] else SCHOENER.get(t, t)
    return {z["r"]: {
        "id": f"{v}-{z['r']}", "v": [v], "l": liga, "r": z["r"], "k": z["k"], "z": z["z"],
        "h": n(z["heim"]), "g": n(z["gast"]), "heim": v if z["heim"] == KURZ[v] else "",
        "o": heimort if z["heim"] == KURZ[v] else "", "fest": bool(z["z"]), "erg": z["erg"],
    } for z in zeilen if z["r"] is not None and KURZ[v] in (z["heim"], z["gast"])}


def abgleich(v: str, spiele: dict[int, dict], zeilen: list[dict]) -> int:
    """Termin und Ergebnis der Vereinsseite haben Vorrang, wenn Heimrecht und Spieltag passen."""
    n = 0
    for z in zeilen:
        s = spiele.get(z["r"])
        if not s or KURZ[v] not in (z["heim"], z["gast"]) or (s["heim"] == v) != (z["heim"] == KURZ[v]):
            continue
        if z["z"]:
            n += (s["k"], s["z"]) != (z["k"], z["z"])
            s["k"], s["z"] = z["k"], z["z"]
        s["erg"] = z["erg"] or s["erg"]
    return n


def offene_ab(kuerzel: str, seite: str, runden: list[int], fest: set[int], ol: list[dict]) -> set[int]:
    """Welche der kommenden Spieltage sind noch nicht terminiert? Nach dem ersten offenen auch alle späteren."""
    for r in sorted(runden):
        if r in fest:
            continue
        try:
            zeilen = tabelle(hole(f"{HS}{seite}~_matchday-{r}.html").text)
            offen = platzhalter(zeilen) if zeilen else None
        except requests.RequestException as exc:
            print(f"[WARN] Spieltag {r} {seite}: {type(exc).__name__}", file=sys.stderr)
            offen = None
        if offen is None:  # Rückfall auf OpenLigaDB
            offen = platzhalter([{"k": m["matchDateTime"][:10], "z": m["matchDateTime"][11:16]} for m in ol if m["group"]["groupOrderID"] == r])
        if offen and r != LETZTER.get(kuerzel):
            return {x for x in runden if x >= r and x != LETZTER.get(kuerzel)}
        fest.add(r)
    return set()


def sammle(heute: date, alt: dict) -> dict:
    jahr = saison(heute)
    fest = {k: set(x) for k, x in alt.get("fest", {}).items()} if alt.get("saison") == jahr else {}
    alte = alt.get("spiele", []) if alt.get("saison") == jahr else []
    ligen, alle, probleme = {}, {}, []

    for v, (name, liga, kuerzel, _, seite, nr, _o) in VEREINE.items():
        zeilen = []
        try:
            html = hole(f"{HS}{seite}~team_id-{nr}.html").text
            zeilen = tabelle(html) if saison_passt(html, jahr) else []
        except requests.RequestException as exc:
            print(f"[WARN] {name}: {type(exc).__name__}", file=sys.stderr)
        alt_v = {s["r"]: {**s, "v": [v], "heim": v if s["heim"] == v else "", "o": s["o"] if s["heim"] == v else ""} for s in alte if v in s["v"]}
        spiele: dict[int, dict] = {}
        geaendert = 0
        if kuerzel:
            if kuerzel not in ligen:
                try:
                    ligen[kuerzel] = hole(f"{OL}{kuerzel}/{jahr}").json()
                except (requests.RequestException, ValueError) as exc:
                    print(f"[WARN] OpenLigaDB {kuerzel}: {type(exc).__name__}", file=sys.stderr)
                    ligen[kuerzel] = []
            spiele = aus_openliga(v, ligen[kuerzel]) or alt_v  # ohne OpenLigaDB: alter Stand mit neuen Terminen
            geaendert = abgleich(v, spiele, zeilen)
        else:
            spiele = aus_hessenschau(v, zeilen) or alt_v
        if not zeilen or not spiele:
            probleme.append(name)
        if kuerzel in FUSSBALL:
            runden = [r for r, s in spiele.items() if s["k"] >= heute.isoformat() and not s["erg"]]
            for r in offene_ab(kuerzel, seite, runden, fest.setdefault(kuerzel, set()), ligen[kuerzel]):
                spiele[r]["fest"] = False
                spiele[r]["ab"], spiele[r]["bis"] = spanne(spiele[r]["k"])
        print(f"{name}: {len(spiele)} Spiele, {geaendert} Termine korrigiert, {sum(not s['fest'] for s in spiele.values())} offen", file=sys.stderr)
        for s in spiele.values():
            if s["id"] in alle:  # Kölner Derby: ein Spiel, zwei Vereine
                d = alle[s["id"]]
                d["v"] = sorted(set(d["v"] + s["v"]))
                d["heim"], d["o"] = d["heim"] or s["heim"], d["o"] or s["o"]
            else:
                alle[s["id"]] = s

    return {
        "stand": datetime.now(timezone.utc).isoformat(timespec="seconds"), "saison": jahr, "probleme": probleme,
        "fest": {k: sorted(x) for k, x in fest.items()},
        "spiele": sorted(alle.values(), key=lambda s: (s["k"], s["z"], s["id"])),
    }


def main() -> None:
    alt = json.loads(ZIEL.read_text(encoding="utf-8")) if ZIEL.exists() else {}
    neu = sammle(date.today(), alt)
    if not neu["spiele"]:
        raise SystemExit("Keine Spiele gefunden, alter Stand bleibt.")
    ZIEL.write_text(json.dumps(neu, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{len(neu['spiele'])} Spiele gespeichert.")


if __name__ == "__main__":
    main()
