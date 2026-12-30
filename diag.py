import json,collections,time,html,requests,re,sys,os
sys.stderr=sys.stdout
print("== Einzel")
old=json.load(open("known_events.json"))
import main
t=time.time(); main.main(); print("Lauf 1 Sek",int(time.time()-t))
new=json.load(open("known_events.json")); neu=json.load(open("neu.json"))
print("alt",len(old),"neu",len(new),"Pushes", [(k["t"],k["k"]) for k in neu["konzerte"] if k["am"]>=neu["stand"]])
print("ohne Halle vorher",sum(e["venue"]=="Cologne" for e in old),"nachher",sum(e["venue"]=="Cologne" for e in new))
v=collections.Counter(e["venue"] for e in new)
print({k:v[k] for k in("Live Music Hall","Luxor","RheinEnergieSTADION","Die Kantine","Gebäude 9","Club Bahnhof Ehrenfeld","YUCA","Essigfabrik")})
print("voll",sum(bool(e.get("group_full")) for e in new))
for q in("aggu","blackout","kraftklub","rzte","poet soc","rush -","royal blood","karnivool","basht","seconds","but thieves","siegfried","rosenkav","letzte bus"):
    print(q,[(e["date"][:10],e["artist"][:40],e["venue"],e["source"][:5]) for e in new if q in e["artist"].lower()])
t=time.time(); main.main(); print("Lauf 2 Sek",int(time.time()-t))
print("Pushes Lauf 2",[(k["t"],k["k"]) for k in json.load(open("neu.json"))["konzerte"] if k["am"]>neu["stand"]])
c=collections.Counter((e["artist"].lower(),e["date"][:10]) for e in new); print("doppelt",[k for k,n in c.items() if n>1][:10])
from rapidfuzz import fuzz
pool=collections.defaultdict(list)
for e in new: pool[e["date"][:10]].append(e["artist"].lower())
ev=[];p=1
while p<60:
    j=requests.get("https://www.koeln.de/wp-json/tribe/events/v1/events",params={"per_page":50,"page":p,"start_date":"2027-01-01","end_date":"2027-12-31","categories":"konzerte"},headers={"User-Agent":"Mozilla/5.0"},timeout=60).json(); ev+=j["events"]
    if p>=j.get("total_pages",1): break
    p+=1
B="https://public-api.eventim.com/websearch/search/api/exploration/v2/productGroups"
miss=[]
for e in ev:
    ti=html.unescape(e["title"]); d=e["start_date"][:10]; ve=e.get("venue"); ve=(ve.get("venue") if isinstance(ve,dict) else "") or ""
    if "Philharmonie" in ve or re.search(r"vip|meet|package|upgrade|ticket|hospitality|experience|pre-show",ti,re.I): continue
    kopf=re.split(r" [–-] | \+ |:",ti)[0].lower()
    if not any(fuzz.partial_ratio(kopf,x)>=80 or fuzz.token_set_ratio(ti.lower(),x)>=80 for x in pool[d]): miss.append((d,ti[:45],ve,(e.get("website")or"")[:60]))
print("koeln.de ohne VIP/Philharmonie: fehlt",len(miss),"von",len(ev))
for m in miss:
    q=re.split(r" [–-] | \+ |:|,",m[1])[0]
    r=requests.get(B,params={"webId":"web__eventim-de","language":"en","search_term":q,"city_names":"Cologne"},headers={"Origin":"None"},timeout=30)
    g=(r.json().get("productGroups") or []) if r.status_code==200 else []
    print(m,"->",[(x["name"][:40],[c["name"] for c in x.get("categories",[])],x["startDate"][:10]) for x in g[:2]])
