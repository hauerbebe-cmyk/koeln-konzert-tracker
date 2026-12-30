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
for q in("aggu","blackout","kraftklub","rzte","fontaines","poet","rush","royal blood","karnivool","basht","30 seconds","thirty","but thieves","sammy","siegfried","rosenkav"):
    print(q,[(g["name"],locs(g)) for g in c.values() if q in g["name"].lower()])
print("Schlüssel",sorted(next(iter(c.values())).keys()))
from rapidfuzz import fuzz
known=json.load(open("known_events.json"))
pool=collections.defaultdict(list)
for g in c.values():
    for l in locs(g): pool[l[0]].append(g["name"].lower())
old=collections.defaultdict(list)
for e in known: old[e["date"][:10]].append(e["artist"].lower())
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
print("alt gefunden",a,"neu gefunden",b,"von",len(ev)); print("fehlt",len(miss),collections.Counter(m[2] for m in miss).most_common(30)); print(miss[:60])
