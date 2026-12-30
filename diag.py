import collections, os, json, time, requests, html
exec(open("/dev/stdin").read()) if False else None
B="https://public-api.eventim.com/websearch/search/api/exploration/v2/productGroups"
H={"Origin":"None","Sec-Fetch-Site":"cross-site"}
P={"webId":"web__eventim-de","language":"en","auto_suggest":"false","sort":"DateAsc","tags":"DISABLE_FBS","categories":"Concerts"}
def alle(**k):
    s={};n=1
    while True:
        j=requests.get(B,params={**P,**k,"page":n},headers=H,timeout=30).json()
        for g in j.get("productGroups") or []: s[g["productGroupId"]]=g
        if n>=j.get("totalPages",1): return s
        n+=1; time.sleep(.2)
def locs(g):
    o=[]
    for x in g.get("products") or []:
        l=((x.get("typeAttributes")or{}).get("liveEntertainment")or{}); o.append(((l.get("startDate")or"")[:10],(l.get("location")or{}).get("city"),(l.get("location")or{}).get("name"),x.get("status")))
    return o
print("== Einzel")
c=alle(city_names="Cologne"); k=alle(search_term="Köln")
print("nur bei Köln-Suche:",[(g["name"],locs(g)) for i,g in k.items() if i not in c][:20])
print("Produkte pro Show",collections.Counter(len(g.get("products")or[]) for g in c.values()))
print("Staedte",collections.Counter(l[1] for g in c.values() for l in locs(g)))
print("Status",collections.Counter(l[3] for g in c.values() for l in locs(g)))

def alle2(**k):
    s={};n=1;req=0
    while True:
        r=requests.get(B,params={**P,**k,"page":n},headers=H,timeout=30); req+=1
        if r.status_code!=200: print("HTTP",r.status_code,k); return s
        j=r.json()
        for g in j.get("productGroups") or []: s[g["productGroupId"]]=g
        if n>=j.get("totalPages",1): return s
        n+=1; time.sleep(.15)
import datetime as D
def termine(gs): return {(g["productGroupId"],l[0],l[2]) for g in gs for l in locs(g)}
basis=termine(c.values())
f2=[g for g in c.values() if "LETZTE BUS" in g["name"].upper()]
print("Fanta",[(g["name"],locs(g),g["productCount"]) for g in f2])
t=alle2(city_names="Cologne",date_from="2027-02-01",date_to="2027-02-28")
print("Fenster Feb: Shows",len(t),"Daten",sorted({l[0] for g in t.values() for l in locs(g)}))
t0=time.time(); w=set(); voll=0; d=D.date(2026,12,31); extra={}
while d<D.date(2028,12,31):
    e=d+D.timedelta(days=6)
    gs=alle2(city_names="Cologne",date_from=str(d),date_to=str(e))
    for g in gs.values():
        extra[g["productGroupId"]]=g["name"]
        ls=locs(g)
        if len(ls)>=2: voll+=1
    w|=termine(gs.values()); d=e+D.timedelta(days=1)
print("Wochenfenster",len(w),"Basis",len(basis),"zusätzlich",len(w-basis),"fehlt",len(basis-w),"Sek",int(time.time()-t0),"volle",voll)
print(collections.Counter(extra[x[0]] for x in w-basis).most_common(40))
print(list(basis-w)[:10])
for g in c.values(): pass
c2=c
pool_extra=w
print("Schlüssel",sorted(next(iter(c.values())).keys()))
from rapidfuzz import fuzz
known=json.load(open("known_events.json"))
pool=collections.defaultdict(list)
for g in c.values():
    for l in locs(g): pool[l[0]].append(g["name"].lower())
old=collections.defaultdict(list)
for e in known: old[e["date"][:10]].append(e["artist"].lower())
for (i,d0,_) in w: pool[d0].append(extra[i].lower())
def hat(p,t,d): return any(fuzz.token_set_ratio(t.lower(),x)>=80 for x in p[d])
ev=[];p=1
while p<60:
    r=requests.get("https://www.koeln.de/wp-json/tribe/events/v1/events",params={"per_page":50,"page":p,"start_date":"2027-01-01","end_date":"2027-12-31","categories":"konzerte"},headers={"User-Agent":"Mozilla/5.0"},timeout=60)
    if r.status_code!=200: print("koeln.de",r.status_code,p); break
    j=r.json(); ev+=j["events"]
    if p>=j.get("total_pages",1): break
    p+=1
print("koeln.de",len(ev))
def ven(e):
    v=e.get("venue"); return (v.get("venue") if isinstance(v,dict) else "") or ""
def tm_(p): return hat(p,"",0)
a=b=0;miss=[]
tmk=collections.defaultdict(list)
for e in known:
    if e["source"]=="ticketmaster": tmk[e["date"][:10]].append(e["artist"].lower())
for e in ev:
    t=html.unescape(e["title"]).split(" – ")[0].split(" - ")[0]; d=e["start_date"][:10]
    o=hat(old,t,d); n=hat(pool,t,d) or hat(tmk,t,d)
    a+=o; b+=n
    if not n: miss.append((d,html.unescape(e["title"])[:50],ven(e)))
print("alt gefunden",a,"neu gefunden",b,"von",len(ev)); print("fehlt",len(miss),collections.Counter(m[2] for m in miss).most_common(30)); print([m for m in miss if m[2]!="Kölner Philharmonie"][:90])
