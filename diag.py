import requests, collections, os, json, time
B="https://public-api.eventim.com/websearch/search/api/exploration/v2/productGroups"
H={"Origin":"None","Sec-Fetch-Site":"cross-site"}
P={"webId":"web__eventim-de","language":"en","auto_suggest":"false","sort":"DateAsc","tags":"DISABLE_FBS","categories":"Concerts"}
def get(page=1,**k):
    p={**P,**k,"page":page}; p={a:b for a,b in p.items() if b is not None}
    r=requests.get(B,params=p,headers=H,timeout=30); 
    if r.status_code!=200: return {"err":r.status_code,"t":r.text[:200]}
    return r.json()
def locs(g):
    o=[]
    for x in g.get("products") or []:
        l=((x.get("typeAttributes")or{}).get("liveEntertainment")or{}); o.append((l.get("startDate","")[:10],(l.get("location")or{}).get("city"),(l.get("location")or{}).get("name"),x.get("status")))
    return o
print("== Einzelsuche")
for q in ["Ski Aggu","Blackout Problems","Kraftklub","Delain","Whitechapel","PaulWetz","Dead Poet Society","Live Music Hall","Live Music Hall Köln","RheinEnergieStadion","Luxor Köln","Gebäude 9"]:
    j=get(search_term=q); print("##",q,{k:v for k,v in j.items() if k!="productGroups" and k!="facets"} if "err" in j else (j.get("totalResults"),j.get("totalPages")))
    for g in (j.get("productGroups") or [])[:5]: print("   ",g.get("name"),g.get("categories") and [c.get("name") for c in g["categories"]],g.get("productCount"),locs(g))
j=get(search_term="Köln"); print({k:(v if not isinstance(v,(list,dict)) else type(v).__name__) for k,v in j.items()})
print("== Varianten")
def alle(**k):
    seen={};n=1
    while True:
        j=get(n,**k)
        if "err" in j: print("  Fehler",j,"Seite",n); break
        gs=j.get("productGroups") or []
        for g in gs: seen[g["productGroupId"]]=g
        if not gs or n>=j.get("totalPages",1): break
        n+=1; time.sleep(.2)
    k2=[(g["name"],l) for g in seen.values() for l in locs(g) if (l[1]or"").lower() in("köln","cologne")]
    v=collections.Counter(l[2] for _,l in k2)
    print(k,"Seiten",n,"/",j.get("totalPages"),"total",j.get("totalResults"),"Shows",len(seen),"Köln-Termine",len(k2),"LMH",sum(c for a,c in v.items() if "music hall" in (a or"").lower()),"Stadion",sum(c for a,c in v.items() if "stadion" in (a or"").lower()),"Luxor",sum(c for a,c in v.items() if "luxor" in (a or"").lower()))
    return seen,v
a,va=alle(search_term="Köln")
b,vb=alle(search_term="Cologne")
c,vc=alle(city_names="Köln")
d,vd=alle(city_names="Cologne")
e,ve=alle(search_term="Köln",language="de",categories="Konzerte")
f,vf=alle(city_names="Köln",language="de",categories="Konzerte")
g,vg=alle(city_names="Köln",top="50")
for n,v in(("search",va),("city",vc),("city de",vf)): print(n,v.most_common(90))
print("== Ticketmaster")
K=os.environ["TICKETMASTER_API_KEY"]
def tm(**k):
    r=[];p=0
    while True:
        x=requests.get("https://app.ticketmaster.com/discovery/v2/events.json",params={"apikey":K,"countryCode":"DE","size":200,"page":p,**k},timeout=30)
        if x.status_code!=200: print("  HTTP",x.status_code); break
        y=x.json(); r+=y.get("_embedded",{}).get("events",[]); 
        if p>=y.get("page",{}).get("totalPages",1)-1: break
        p+=1
    vv=collections.Counter(((z.get("_embedded",{}).get("venues")or[{}])[0].get("name"),((z.get("_embedded",{}).get("venues")or[{}])[0].get("city")or{}).get("name")) for z in r)
    print(k,len(r),vv.most_common(40)); return r
tm(city="Cologne",classificationName="Music"); tm(city="Köln",classificationName="Music"); tm(latlong="50.9375,6.9603",radius=15,unit="km",classificationName="Music")
for q in("Ski Aggu","Kraftklub","Blackout Problems","Oasis"):
    r=tm(keyword=q); print([(z["name"],z["dates"]["start"].get("localDate"),(z.get("_embedded",{}).get("venues")or[{}])[0].get("name")) for z in r][:12])
print("== Hallen-Seiten")
for u in ["https://www.livemusichall.de/","https://www.livemusichall.de/programm","https://www.livemusichall.de/events","https://www.luxor-koeln.de/","https://www.gebaeude9.de/","https://www.koelnersportstaetten.de/","https://www.rheinenergiestadion.de/","https://www.koeln.de/wp-json/tribe/events/v1/events?per_page=5","https://www.koeln.de/wp-json/tribe/events/v1/events?per_page=5&search=kraftklub"]:
    try:
        r=requests.get(u,timeout=25,headers={"User-Agent":"Mozilla/5.0"}); print(u,r.status_code,r.url,len(r.text),"ld+json" in r.text,"Aggu" in r.text, r.text[:150].replace("\n"," "))
    except Exception as x: print(u,type(x).__name__)
