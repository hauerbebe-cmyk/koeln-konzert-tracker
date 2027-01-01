import requests,json,uuid,collections,re
from datetime import datetime,timedelta,timezone
from bs4 import BeautifulSoup
s=requests.Session(); s.headers["User-Agent"]="Mozilla/5.0 (privater Sportkalender, ein Abruf am Tag)"
def g(u,**k):
    try:
        r=s.get(u,timeout=30,**k); print("GET",r.status_code,len(r.content),r.headers.get("content-type"),r.url[:160]); return r
    except Exception as e: print("FEHLER",u,repr(e)[:200])
r=g("https://www.magentasport.de/programm"); b=BeautifulSoup(r.text,"html.parser")
for x in b.find_all("script"):
    t=x.string or ""; 
    if x.get("type") or len(t)>3000: print("SCRIPT",x.get("type"),x.get("id"),len(t),re.sub(r"\s+"," ",t)[:700])
for x in b(["script","style","svg","noscript"]): x.decompose()
m=b.find("main") or b.body; t=re.sub(r"\n\s*\n+","\n",m.get_text("\n",strip=True)); print("TEXT",len(t)); print(t[:5000])
z=m.find(string=re.compile("Iserlohn|Augsburg|Eisbären")); 
if z:
    p=z.parent
    for _ in range(7): p=p.parent if p.parent else p
    print("HTML",re.sub(r"\s+"," ",str(p))[:4500])
print("LINKS",[a.get("href") for a in m.find_all("a") if "programm" in (a.get("href") or "")][:30])
r=g("https://tvheute.at/robots.txt"); print(r.text[:500] if r is not None else "")
B="https://feed.entertainment.tv.theplatform.eu/f/mdeprod/mdeprod-all-channel-schedules"; LOC="http://data.entertainment.tv.theplatform.eu/entertainment/data/Location/245991976396"
IDS={"Das Erste":259549736360,"ZDF":262264872014,"SPORT1":389265448052,"Eurosport 1":262731304141,"Eurosport 2":274351656128,"DF1":389263912245,"Sky Sport Mix":389263912250,"Sky Sport PL":389263912232,"RTL":259549736358,"Sky Sport Golf":389263912231,"Sky Sport Tennis":389264936243,"MS Sport":389266472165,"Freesports":736340520422}; N={str(v):k for k,v in IDS.items()}
j=datetime.now(timezone.utc).replace(hour=0,minute=0,second=0,microsecond=0); iso=lambda d:d.strftime("%Y-%m-%dT%H:%M:%S.000Z")
for tg in (0,1):
    d=g(B,params={"byId":"|".join(N),"byListingTime":f"{iso(j+timedelta(days=tg))}~{iso(j+timedelta(days=tg+1))}","byLocationId":LOC,"cid":f"{uuid.uuid4()}::{uuid.uuid4()}"}).json()
    for e in d.get("entries",[]):
        n=N[e["id"].rsplit("/",1)[-1]]; l=e.get("listings",[]); print("##",n,len(l),dict(collections.Counter(str(x.get("airingType")) for x in l)))
        for x in l:
            if any("port" in (q.get("title") or "") for q in x["program"].get("tags",[])) and (x.get("airingType") or n in("MS Sport","Freesports","Sky Sport Golf")): print("  ",datetime.fromtimestamp(x["startTime"]/1000,timezone.utc).strftime("%d %H:%M"),x["airingType"],"|",x["program"]["title"],"|",x["program"].get("secondaryTitle"))
