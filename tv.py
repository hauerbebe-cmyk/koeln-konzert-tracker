"""Live-Sport im Fernsehen und Stream für die Dennis-App -> tv.json

Quellen, je Lauf einmal und mit Pausen:
  Senderprogramm  offener Programmfeed von MagentaTV (Free-TV, Sky Sport, Eurosport, Sportdigital), mit Live-Kennzeichen
  MagentaSport    die Programmseite magentasport.de/programm
  DAZN            die Senderseite auf tvheute.at
  Prime Video     siehe prime.py

Gespeichert werden nur Fakten: Zeit, Sportart, Wettbewerb, Begegnung, Sender. Fällt eine Quelle aus,
bleiben ihre Einträge vom letzten Lauf stehen und sie taucht unter "probleme" auf.
"""

from __future__ import annotations

import html
import json
import re
import sys
import time
import unicodedata
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup

ZIEL = Path(__file__).parent / "tv.json"
BERLIN = ZoneInfo("Europe/Berlin")
TAGE = 8
KOPF = {"User-Agent": "Mozilla/5.0 (privater Sportkalender, wenige Abrufe am Tag)"}
FEED = "https://feed.entertainment.tv.theplatform.eu/f/mdeprod/mdeprod-all-channel-schedules"
ORT = "http://data.entertainment.tv.theplatform.eu/entertainment/data/Location/245991976396"

# Sender-ID: (Name, Anbieter). frei = ohne Abo zu sehen
SENDER = {
    259549736360: ("Das Erste", "frei"), 262264872014: ("ZDF", "frei"), 262729768194: ("ZDFneo", "frei"), 389266472186: ("ZDFinfo", "frei"),
    389264424246: ("ONE", "frei"), 262730280155: ("3sat", "frei"), 389264424233: ("ARD-alpha", "frei"),
    262729768202: ("WDR", "frei"), 274352679975: ("NDR", "frei"), 262730792005: ("BR", "frei"), 274350120291: ("SWR", "frei"),
    274352168018: ("MDR", "frei"), 274350120288: ("hr", "frei"), 274351656123: ("rbb", "frei"), 274352679976: ("SR", "frei"), 274352679971: ("Radio Bremen", "frei"),
    262270504164: ("SAT.1", "frei"), 262270504165: ("ProSieben", "frei"), 389264424238: ("ProSieben MAXX", "frei"), 262280744415: ("Kabel Eins", "frei"),
    259549736358: ("RTL", "frei"), 274351656122: ("NITRO", "frei"), 274351656126: ("RTLup", "frei"), 262282280173: ("VOX", "frei"), 262277160057: ("RTLZWEI", "frei"),
    389263912245: ("DF1", "frei"), 274351656120: ("DMAX", "frei"), 389265960210: ("TELE 5", "frei"), 262731304145: ("WELT", "frei"),
    389265448052: ("SPORT1", "frei"), 262731304141: ("Eurosport 1", "frei"), 389263912234: ("More Than Sports TV", "frei"), 736340520422: ("World of Freesports", "frei"),
    274351656128: ("Eurosport 2", "dazn"), 389264424241: ("Sportdigital", "dazn"), 389265960236: ("Sportdigital1+", "magenta"),
    389266472165: ("MS Sport", "magenta"),
    389265448072: ("Sky Sport Top Event", "wow"), 389263912232: ("Sky Sport Premier League", "wow"), 389263912250: ("Sky Sport Mix", "wow"),
    389264936243: ("Sky Sport Tennis", "wow"), 389263912236: ("Sky Sport F1", "wow"), 389263912231: ("Sky Sport Golf", "wow"), 389264424237: ("Sky Sport Bundesliga", "wow"),
    **{i: (f"Sky Sport {n}", "wow") for n, i in enumerate((389263912242, 389264936252, 389264424271, 389266472169, 389263912221, 389264936258, 389266472171, 389265960226, 389264936247, 389266472183), 1)},
    **{i: (f"Sky Sport Bundesliga {n}", "wow") for n, i in enumerate((389263912237, 389265960192, 389265448068, 389264424240, 389265448062, 389264424242, 389263912224, 389264936260, 389265448058, 389264936256), 1)},
}

# Reihenfolge zählt: das erste Muster, das passt, gewinnt
SPORT = [
    ("football", r"\bnfl\b|ncaa.*football|american football|\belf\b|super bowl|\bcfp\b|\bbowl\b|week 1\d"),
    ("eishockey", r"\bnhl\b|eishockey|(?-i:\bDEL2?\b)|penny del|iihf|\bshl\b|\bkhl\b|champions hockey league|ice hockey"),
    ("handball", r"handball|\behf\b|\bhbl\b"),
    ("basketball", r"basketball|\bnba\b|\bwnba\b|\bbbl\b|euroleague|eurocup|\bfiba\b|\bslb\b|\bncaa\b|\bacb\b|korbj"),
    ("darts", r"darts|\bpdc\b"),
    ("snooker", r"snooker|billard|\bpool\b"),
    ("tennis", r"tennis|\batp\b|\bwta\b|united cup|davis cup|billie jean|wimbledon|roland garros|australian open|laver cup|\bus open\b(?!.*golf)"),
    ("golf", r"golf|\bpga\b|\blpga\b|ryder cup|dp world tour|the masters"),
    ("wintersport", r"ski ?springen|skilanglauf|ski alpin|alpiner? ski|biathlon|vierschanzen|nordische kombination|rodeln|\bbob\b|skeleton|eisschnelllauf|eiskunstlauf|snowboard|ski ?cross|ski ?freestyle|freestyle ?ski|skiflug|curling|winter ?sport|langlauf|\bfis\b|tour de ski|ski-weltcup|riesenslalom|\bslalom\b"),
    ("motorsport", r"formel|\bf[123]\b|motogp|moto[23]|motorrad|superbike|nascar|\bdtm\b|rallye?|\bwrc\b|indycar|\bwec\b|supercars|motorsport|\bgt\b|dakar|speedway"),
    ("radsport", r"radsport|cyclo-?cross|tour de|\bgiro\b|vuelta|radrennen|paris-roubaix|\buci\b|x2o|superprestige|bahnrad"),
    ("kampfsport", r"boxen|boxing|\bufc\b|\bmma\b|fight|kickbox|muay thai|kampfsport|wrestling|lucha|\bwwe\b|\baew\b|\btna\b|judo|ringen|smackdown"),
    ("volleyball", r"volleyball|\bcev\b"),
    ("hockey", r"hockey"),
    ("baseball", r"baseball|\bmlb\b"),
    ("leichtathletik", r"leichtathletik|marathon|diamond league|triathlon|ironman|hyrox"),
    ("pferdesport", r"pferde|racing season|reit(en|sport)|galopp|\bchio\b"),
    ("rugby", r"rugby|six nations|cricket"),
    ("fussball", r"fu(ß|ss)ball|bundesliga|premier league|\bpl\b|\befl\b|la ?liga|serie [ab]\b|ligue|dfb|uefa|fifa|champions league|europa league|conference league|pro league|premiership|primeira|a-league|\b[23]\. ?liga|regionalliga|nations league|soccer|budenzauber|eredivisie|libertadores|super ?cup|\bcup\b|pokal|super ?lig|ekstraklasa|national league"),
]
SPORT = [(k, re.compile(m, re.I)) for k, m in SPORT]
# nur für Liebhaber, in der App eingeklappt
NISCHE = re.compile(r"\bncaa\b|\bslb\b|racing season|national league|muay thai|rajadamnern|college|scottish|saudi|a-league|cyclo|x2o|superprestige|supercars|mlb network|goliath|highlights?\b|whip-?around|redzone.*cam|pre-?show|countdown|vorlauf|u1[5-9]\b|womens? |women's|primeira|premiership|ekstraklasa|national rugby|nll\b|all goals|analyse|lacrosse|padel|pickleball|goal rush|shl\b", re.I)
KURZ = {"PL": "Premier League", "EFL": "Championship", "BL": "Bundesliga", "2. BL": "2. Bundesliga", "F1": "Formel 1", "F2": "Formel 2", "F3": "Formel 3", "WSL": "Women's Super League"}
# läuft zwar in der DAZN-App, steckt aber nicht im normalen Abo (NHL.TV, NFL Game Pass, College-Sport, BasketballTV, Rally TV, ELF; die NBA hat in Deutschland Sky und Prime)
EXTRAPASS = re.compile(r"\bnhl\b|\bnfl\b|\bncaa\b|college (gameday|football|basketball)|game pass|\bnba\b|\bslb\b|super league basketball|\bfiba\b|\bacb\b|liga endesa|betclic|basketball champions league|basketball super league|rally ?tv|\bwrc\b|european league of football|(?-i:\bELF\b)", re.I)
MUELL = re.compile(r"kein programm|sendepause|winter sports on eurosport|programmübersicht|test(event|bild)", re.I)


def netz(url: str, **k) -> requests.Response:
    for v in range(3):
        try:
            r = requests.get(url, headers={**KOPF, **k.pop("headers", {})}, timeout=60, **k)
            r.raise_for_status()
            return r
        except requests.RequestException:
            if v == 2:
                raise
            time.sleep(4 * (v + 1))
    raise RuntimeError("unerreichbar")


def sauber(t: str | None) -> str:
    return re.sub(r"\s+", " ", html.unescape(t or "")).strip(" ,-–|")


def sportart(*texte: str) -> str:
    for t in texte:
        for k, m in SPORT:
            if t and m.search(t):
                return k
    return "sonst"


def heimzuerst(t: str) -> str:
    """„Gast @ Heim“ und „Heim v Gast“ werden zu „Heim - Gast“"""
    if m := re.match(r"^((?:[^:@]{3,40}: )?)(.+?) @ ([^,(]+?)(\s*[,(].*)?$", t):
        return f"{m[1]}{m[3]} - {m[2]}{m[4] or ''}"
    return re.sub(r"\s+(?:v|vs\.?)\s+", " - ", t)


def eintrag(start: datetime, ende: datetime | None, sport: str, w: str, t: str, sender: str, anb: str) -> dict:
    s = start.astimezone(BERLIN)
    e = ende.astimezone(BERLIN) if ende and ende - start >= timedelta(minutes=20) else None
    return {"ts": int(start.timestamp()), "k": s.strftime("%Y-%m-%d"), "z": s.strftime("%H:%M"), "e": e.strftime("%H:%M") if e else "",
            "s": sport, "w": w[:60], "t": heimzuerst(t)[:140], "c": [[sender, anb]]}


# ---- Senderprogramm
def titel_teilen(titel: str, unter: str, text: str) -> tuple[str, str]:
    """-> (Wettbewerb, Was)"""
    t, u = sauber(titel), sauber(unter)
    if m := re.match(r"^live\s+([^:]{1,40}):\s*(.+)$", t, re.I):
        return KURZ.get(m[1].strip(), m[1].strip()), m[2]
    if m := re.match(r"^live:?\s+(.+?),\s*([^,]+?)(\s*\([^)]*\))?$", t, re.I):
        return (m[2] + (m[3] or "")).strip(), m[1]
    t = re.sub(r"^live:?\s+|\s+live\b(?=$|\s+-)", "", t, flags=re.I).strip()
    if t.lower() in {"sportschau", "zdfsportstudio", "sport im westen", "sport im osten", "sportclub", "sport extra"} or re.match(r"(sportschau|zdf ?sport|sport (im|extra)|sportclub)", t, re.I):
        kern = re.split(r"\b(?:Reporter|Moderation|Kommentar|Experte|Expertin|Übertragung|Berichte und|Im Anschluss)\b", sauber(text))[0]
        kern = sauber(re.sub(r"\bca\. ?\d{1,2}[.:]\d\d( Uhr)?", "", kern))
        return t, sauber(" ".join(x for x in (u, kern if kern.lower() != u.lower() and not kern.lower().startswith(u.lower() or "\0") else kern[len(u):]) if x))[:140] or t
    if u and u.lower() != t.lower():
        return t, u
    if m := re.match(r"^(.+?),\s*([^,]+)$", t):
        return m[2], m[1]
    return "", t


def programm(heute: datetime) -> list[dict]:
    ids, out, s = list(SENDER), [], requests.Session()
    iso = lambda d: d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    sitzung = str(uuid.uuid4())
    for tag in range(TAGE):
        for i in range(0, len(ids), 20):
            r = netz(FEED, params={"byId": "|".join(map(str, ids[i:i + 20])), "byListingTime": f"{iso(heute + timedelta(days=tag))}~{iso(heute + timedelta(days=tag + 1))}",
                                   "byLocationId": ORT, "cid": f"{sitzung}::{uuid.uuid4()}"})
            d = r.json()
            if "entries" not in d:
                raise ValueError(f"Programmfeed: {str(d)[:120]}")
            for e in d["entries"]:
                name, anb = SENDER.get(int(e["id"].rsplit("/", 1)[-1]), ("", ""))
                for x in e.get("listings") or []:
                    p = x.get("program") or {}
                    tags = " ".join(q.get("title") or "" for q in p.get("tags") or [])
                    if not name or x.get("airingType") != "live" or "300-Sport" not in tags or re.search(r"Dokumentation|Talkshow|Magazin", tags) or MUELL.search(p.get("title") or ""):
                        continue
                    w, t = titel_teilen(p.get("title") or "", p.get("secondaryTitle") or "", p.get("description") or "")
                    text = sauber(p.get("description"))
                    out.append(eintrag(datetime.fromtimestamp(x["startTime"] / 1000, timezone.utc), datetime.fromtimestamp(x["endTime"] / 1000, timezone.utc),
                                       sportart(w, t, p.get("title") or "", tags.replace("300-Sport", ""), text), w, t, name, anb))
            time.sleep(0.7)
    if not out:
        raise ValueError("Programmfeed ohne Live-Sport")
    return out


# ---- MagentaSport: die Seite trägt ihre Daten als JSON in einem Attribut
def _suche(x, out: list) -> None:
    if isinstance(x, dict):
        if isinstance(x.get("metadata"), dict) and "scheduled_start" in x["metadata"]:
            out.append(x)
        else:
            for v in x.values():
                _suche(v, out)
    elif isinstance(x, list):
        for v in x:
            _suche(v, out)


def magenta(heute: datetime) -> list[dict]:
    b, roh, out = BeautifulSoup(netz("https://www.magentasport.de/programm").text, "html.parser"), [], []
    for el in b.find_all(True):
        for v in el.attrs.values():
            if isinstance(v, str) and "scheduled_start" in v:
                try:
                    _suche(json.loads(v), roh)
                except ValueError:
                    pass
    for x in roh:
        m = x["metadata"]
        if m.get("is_test_event") or x.get("is_test_event") or m.get("state") == "post":
            continue
        start = datetime.fromtimestamp(int(m["scheduled_start"]["utc_timestamp"]), timezone.utc)
        if not heute <= start < heute + timedelta(days=TAGE):
            continue
        ende = datetime.fromtimestamp(int(m["scheduled_end"]["utc_timestamp"]), timezone.utc) if m.get("scheduled_end") else None
        w, t = sauber(m.get("description_bold")), sauber(m.get("name") or m.get("title"))
        if re.fullmatch(r"TBD\s*[-–]\s*TBD", t):
            t = sauber(m.get("description_regular")) or "Teams stehen noch nicht fest"
        if t and not MUELL.search(t):
            out.append(eintrag(start, ende, sportart(m.get("sport") or "", w, t), w, t, "MagentaSport", "magenta"))
    if not roh:
        raise ValueError("MagentaSport: Seite sieht anders aus")
    return out


# ---- DAZN
def dazn(heute: datetime) -> list[dict]:
    out = []
    for tag in range(TAGE):
        d = heute.astimezone(BERLIN) + timedelta(days=tag)
        b = BeautifulSoup(netz(f"https://tvheute.at/part/channel-shows/partial/dazn/{d:%d-%m-%Y}").text, "html.parser")
        for tr in b.find_all("tr"):
            u, sp = tr.select_one(".end-col .duration-wrapper") or tr.select_one(".duration-wrapper"), tr.select_one(".title-col")
            if not u or not sp or not u.get("data-start"):
                continue
            teil = lambda q: sauber(e.get_text(" ")) if (e := tr.select_one(q)) else ""
            w, t, unten = teil(".info__title") or teil(".title-col strong"), teil(".info__subtitle"), teil(".title-col .sub")
            art = sauber(unten[: -len(t)] if t and unten.endswith(t) else unten)  # davor steht die Sportart in Großbuchstaben
            if MUELL.search(f"{w} {t}"):
                continue
            w = sauber(re.sub(r"\s*(20)?\d\d/(20)?\d\d(\s*v\d)?|\s*20\d\d(\s*v\d)?$", "", w))
            t = sauber(re.sub(r"\s*\((ESPN|FOX|ABC|CBS|NBC|SEC|ACC)[^)]*\)", "", t))
            out.append(eintrag(datetime.fromisoformat(u["data-start"]), None, sportart(f"{w} {t}", art), re.sub(r"^winter sports$", "Wintersport", re.sub(r"^NCAA.*", "NCAA", w), flags=re.I), t or w, "DAZN", "dazn"))
        time.sleep(1)
    if not out:
        raise ValueError("DAZN: nichts gefunden")
    return out


def extrapass(x: dict) -> bool:
    """Braucht bei DAZN einen eigenen Pass? Die Schweizer National League nur im Eishockey, im Fußball heißt so auch Englands 5. Liga"""
    t = f'{x["w"]} {x["t"]}'
    return bool(EXTRAPASS.search(t)) or (x["s"] == "eishockey" and "national league" in t.lower())


# ---- Gleiche Übertragung auf mehreren Sendern zusammenfassen
LEER = {"fc", "sc", "sv", "ac", "as", "ssc", "cf", "cd", "ca", "ud", "afc", "us", "ss", "tsv", "vfb", "vfl", "tsg", "fsv", "rb", "bc", "club", "de", "1", "04", "05", "96", "1899", "bsc", "calcio", "city", "united", "real", "sporting", "olympique", "stade", "the"}


def worte(t: str) -> set[str]:
    t = unicodedata.normalize("NFKD", t.lower().replace("ß", "ss")).encode("ascii", "ignore").decode()
    w = set(re.findall(r"[a-z0-9]+", t))
    return (w - LEER) or w


def paar(t: str) -> tuple[set[str], set[str]] | None:
    k = re.split(r",| \(", re.sub(r"^[^:]{3,40}:\s+", "", t))[0]
    m = re.split(r"\s+(?:-|–|v|vs\.?|@|gegen)\s+", k, maxsplit=2, flags=re.I)
    return (worte(m[0]), worte(m[1])) if len(m) == 2 else None


def aehnlich(a: set[str], b: set[str]) -> bool:
    return bool(a & b) or any(x[:5] == y[:5] for x in a for y in b if len(x) > 4 and len(y) > 4)


def dauer(x: dict) -> int:
    (h, m), (g, n) = (map(int, x[q].split(":")) for q in ("z", "e"))
    return ((g * 60 + n - h * 60 - m) % 1440) * 60


def gleich(a: dict, b: dict) -> bool:
    if a["s"] != b["s"] and "sonst" not in (a["s"], b["s"]):
        return False
    d = abs(a["ts"] - b["ts"])
    if d > 75 * 60 and a["e"] and b["e"]:  # der Hauptsender steigt oft später ein: solange es sich überschneidet, ist es dieselbe Übertragung
        frueh, spaet = sorted((a, b), key=lambda q: q["ts"])
        if spaet["ts"] - frueh["ts"] < dauer(frueh) - 15 * 60:
            d = 0
    if a["t"].lower() == b["t"].lower() and a["w"].lower() == b["w"].lower():
        return d <= 75 * 60
    p, q = paar(a["t"]), paar(b["t"])
    if not p or not q or d > 75 * 60:
        return False
    return (aehnlich(p[0], q[0]) and aehnlich(p[1], q[1])) or (aehnlich(p[0], q[1]) and aehnlich(p[1], q[0]))


def buendeln(l: list[dict]) -> list[dict]:
    rang = lambda x: 4 if x["c"][0][0] == "DAZN" else {"frei": 0, "wow": 1, "magenta": 2, "dazn": 3, "prime": 3.5}[x["c"][0][1]]  # wessen Zeit und Titel gelten
    out: list[dict] = []
    for x in sorted(l, key=lambda x: (rang(x), x["ts"])):
        y = next((y for y in out if gleich(x, y)), None)
        if not y:
            out.append(x)
            continue
        if {c[1] for c in y["c"]} == {"dazn"} and x["c"][0][0] == "DAZN":  # DAZN nennt Spiele oft doppelt, die spätere Zeit stimmt
            y.update(ts=max(y["ts"], x["ts"]), k=max(y, x, key=lambda q: q["ts"])["k"], z=max(y, x, key=lambda q: q["ts"])["z"])
        if y["s"] == "sonst":
            y["s"] = x["s"]
        for c in x["c"]:
            if c not in y["c"]:
                y["c"].append(c)
        y["e"] = y["e"] or x["e"]
    for x in out:
        if NISCHE.search(f'{x["w"]} {x["t"]}') and not any(a == "frei" for _, a in x["c"]):
            x["n"] = 1
    return sorted(out, key=lambda x: (x["ts"], x["w"], x["t"]))


def main() -> int:
    heute = datetime.now(BERLIN).replace(hour=0, minute=0, second=0, microsecond=0)
    import prime

    alt = json.loads(ZIEL.read_text("utf-8")) if ZIEL.exists() else {}
    alt_von = lambda passt: [{**{k: v for k, v in x.items() if k not in ("id", "n")}, "c": c} for x in alt.get("sport", []) if (c := [q for q in x["c"] if passt(q[0])])]
    roh, probleme = [], []
    for name, f in (("Senderprogramm", programm), ("MagentaSport", magenta), ("DAZN", dazn)):
        try:
            teil = f(heute)
            print(f"{name}: {len(teil)}")
        except Exception as e:  # eine kaputte Quelle darf die anderen nicht mitreißen
            print(f"{name}: FEHLER {e!r}", file=sys.stderr)
            probleme.append(name)
            von = {"MagentaSport", "DAZN", "Prime Video"}
            teil = alt_von(lambda q: q == name if name in von else q not in von)
        if name == "DAZN":
            teil = [x for x in teil if not extrapass(x)]
            print(f"DAZN ohne Extra-Pässe: {len(teil)}")
        roh.append((name, teil))
    if len(probleme) == 3:
        return 1
    teil = prime.prime(heute, alt_von(lambda q: q == "Prime Video"), probleme)
    print(f"Prime Video: {len(teil)}")
    roh.append(("Prime Video", teil))
    l = buendeln([json.loads(json.dumps(x)) for _, t in roh for x in t if x["ts"] >= heute.timestamp()])
    for i, x in enumerate(l):
        x["id"] = re.sub(r"[^a-z0-9]+", "-", "-".join(sorted(worte(x["t"]))))[:48] + "-" + x["k"][5:]
    ZIEL.write_text(json.dumps({"stand": datetime.now(timezone.utc).isoformat(timespec="seconds"), "probleme": probleme, "sport": l}, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(f"{len(l)} Übertragungen in tv.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
