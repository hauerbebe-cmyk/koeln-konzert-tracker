import requests,json,uuid,collections,re
from datetime import datetime,timedelta,timezone
s=requests.Session(); s.headers["User-Agent"]="Mozilla/5.0 (privater Sportkalender, ein Abruf am Tag)"
def g(u,**k):
    try:
        r=s.get(u,timeout=30,**k); print("GET",r.status_code,len(r.content),r.headers.get("content-type"),r.url[:160]); return r
    except Exception as e: print("FEHLER",u,repr(e)[:200])
r=g("https://www.magentasport.de/robots.txt"); print(r.text[:600] if r is not None else "")
r=g("https://www.dazn.com/robots.txt"); print(r.text[:900] if r is not None else "")
for p in ("api/v3/navigation","api/v2/navigation","api/v3/epg","api/v3/epg/2027-01-02","api/v3/program","programm"):
    r=g("https://www.magentasport.de/"+p); 
    if r is not None and r.ok: print("   ",re.sub(r"\s+"," ",r.text)[:1500])
morgen=(datetime.now(timezone.utc)+timedelta(days=1)).strftime("%Y-%m-%d")
for v in ("v5","v6"):
    r=g(f"https://epg.discovery.indazn.com/eu/{v}/Epg",params={"date":morgen,"country":"de","languageCode":"de","openBrowse":"true","timeZoneOffset":"60","brand":"dazn","filters":"Sport:289u5typ3vvnz5osn4ut4kpgb"[:0] or None},headers={"Referer":"https://www.dazn.com/"})
    if r is not None and r.ok:
        d=r.json(); t=d.get("Tiles",[]); print("Kacheln",len(t),list(d)[:10]); print(json.dumps({k:v for k,v in t[0].items() if "mage" not in k},ensure_ascii=False)[:1500] if t else "")
        for x in t[:70]: print("  ",x.get("Type"),x.get("Start"),x.get("End"),"|",x.get("Title"),"|",(x.get("Sport") or {}).get("Title"),"|",(x.get("Competition") or {}).get("Title"),"|",x.get("VideoType"))
        break
for lig in ("del","bl3"):
    r=g(f"https://api.openligadb.de/getmatchdata/{lig}/2026")
    if r is not None and r.ok:
        l=[m for m in r.json() if m["matchDateTime"][:10]>=datetime.now().strftime("%Y-%m-%d")]; print(lig,len(l),[(m["matchDateTime"],m["team1"]["teamName"],m["team2"]["teamName"]) for m in l[:8]])
B="https://feed.entertainment.tv.theplatform.eu/f/mdeprod/mdeprod-all-channel-schedules"; LOC="http://data.entertainment.tv.theplatform.eu/entertainment/data/Location/245991976396"
IDS={"Das Erste":259549736360,"ZDF":262264872014,"SPORT1":389265448052,"Eurosport 1":262731304141,"Eurosport 2":274351656128,"DF1":389263912245,"Sky Sport Mix":389263912250,"Sky Sport PL":389263912232,"RTL":259549736358,"Sky Sport Golf":389263912231,"Sky Sport Tennis":389264936243,"MS Sport":389266472165,"Freesports":736340520422}; N={str(v):k for k,v in IDS.items()}
j=datetime.now(timezone.utc).replace(hour=0,minute=0,second=0,microsecond=0); iso=lambda d:d.strftime("%Y-%m-%dT%H:%M:%S.000Z")
d=g(B,params={"byId":"|".join(N),"byListingTime":f"{iso(j)}~{iso(j+timedelta(days=3))}","byLocationId":LOC,"cid":f"{uuid.uuid4()}::{uuid.uuid4()}"}).json()
for e in d["entries"]:
    n=N[e["id"].rsplit("/",1)[-1]]; l=e["listings"]; print("##",n,len(l),collections.Counter(str(x.get("airingType")) for x in l))
    for x in l:
        if x.get("airingType") and any("port" in (q.get("title") or "") for q in x["program"].get("tags",[])): print("  ",datetime.fromtimestamp(x["startTime"]/1000,timezone.utc).strftime("%d %H:%M"),x["airingType"],"|",x["program"]["title"],"|",x["program"].get("secondaryTitle"))
