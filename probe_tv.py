import requests,json,uuid,collections,sys
from datetime import datetime,timedelta,timezone
B="https://feed.entertainment.tv.theplatform.eu/f/mdeprod/mdeprod-all-channel-schedules"; LOC="http://data.entertainment.tv.theplatform.eu/entertainment/data/Location/245991976396"
IDS={"Das Erste":259549736360,"ZDF":262264872014,"ONE":389264424246,"WDR":262729768202,"SWR":274350120291,"SAT.1":262270504164,"RTL":259549736358,"NITRO":274351656122,"ProSieben":262270504165,"ProSieben MAXX":389264424238,"SPORT1":389265448052,"Eurosport 1":262731304141,"Eurosport 2":274351656128,"DF1":389263912245,"Sportdigital":389264424241,"Sportdigital1+":389265960236,"MagentaSport":389263912227,"Sport 1":262729768197,"Sport 2":389264936251,"Sport 3":389264424230,"Sport 5":389263912222,"Sport 18":389263912240,"Sky Sport Top Event":389265448072,"Sky Sport 1":389263912242,"Sky Sport Mix":389263912250,"Sky Sport PL":389263912232,"Sky Bundesliga 1":389263912237,"More Than Sports":389263912234}
iso=lambda d:d.strftime("%Y-%m-%dT%H:%M:%S.000Z")
jetzt=datetime.now(timezone.utc).replace(hour=0,minute=0,second=0,microsecond=0); s=requests.Session(); s.headers["User-Agent"]="Mozilla/5.0 (privater Sportkalender, ein Abruf am Tag)"
for tag in (0,1,6,10):
    w=f"{iso(jetzt+timedelta(days=tag))}~{iso(jetzt+timedelta(days=tag+1))}"
    r=s.get(B,params={"byId":"|".join(map(str,IDS.values())),"byListingTime":w,"byLocationId":LOC,"cid":f"{uuid.uuid4()}::{uuid.uuid4()}"},timeout=60); print("TAG",tag,r.status_code,len(r.content))
    try: d=r.json()
    except Exception as e: print(r.text[:300]); continue
    N={str(v):k for k,v in IDS.items()}
    for e in d.get("entries",[]):
        n=N.get(e["id"].rsplit("/",1)[-1],"?"); ls=e.get("listings",[]); print("##",n,len(ls))
        if tag==0 and n in("Das Erste","SPORT1","MagentaSport","Sport 1") and ls:
            x=next((q for q in ls if any("sport" in (t.get("title") or "").lower() for t in q["program"].get("tags",[]))),ls[0]); print("ROH",json.dumps({k:v for k,v in x.items() if k!="program"},ensure_ascii=False)[:900]); p=dict(x["program"]); p.pop("thumbnails",None); print("PROG",json.dumps(p,ensure_ascii=False)[:1800])
        if tag in(0,1):
            for x in ls:
                p=x["program"]; t=[(q.get("scheme","")[:9],q.get("title")) for q in p.get("tags",[])]
                if n in("Das Erste","ZDF","ONE","WDR","SWR","SAT.1","RTL","NITRO","ProSieben","ProSieben MAXX","DF1") and not any("port" in (b or "") for a,b in t): continue
                print("  ",datetime.fromtimestamp(x["startTime"]/1000,timezone.utc).strftime("%d %H:%M"),"|",p.get("title"),"|",p.get("secondaryTitle"),"|",[b for a,b in t][:6],"|",(p.get("description") or "")[:60].replace("\n"," "))
r=s.get("https://rail-router.discovery.indazn.com/eu/v10/Rail",params={"platform":"web","id":"Livetvschedule","country":"de","brand":"dazn","languageCode":"de"},headers={"Referer":"https://www.dazn.com/"},timeout=40); print("DAZN linear",r.status_code,len(r.content))
try:
    for t in r.json().get("Tiles",[]): q=t.get("LinearSchedule") or {}; l=[q.get("Now"),q.get("Next"),*(q.get("Later") or [])]; l=[x for x in l if x]; print("##",t.get("Title"),len(l),l[-1]["Start"] if l else ""); print("   ",json.dumps(l[1] if len(l)>1 else {},ensure_ascii=False)[:700])
except Exception as e: print(repr(e),r.text[:200])
