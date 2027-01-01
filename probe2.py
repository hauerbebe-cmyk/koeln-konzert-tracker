import requests,json,re
from datetime import datetime,timedelta
from bs4 import BeautifulSoup
s=requests.Session(); s.headers["User-Agent"]="Mozilla/5.0 (privater Sportkalender, ein Abruf am Tag)"
def g(u,**k):
    try:
        r=s.get(u,timeout=30,**k); print("GET",r.status_code,len(r.content),r.headers.get("content-type"),r.url[:160]); return r
    except Exception as e: print("FEHLER",u,repr(e)[:200])
r=g("https://www.magentasport.de/llms.txt"); print(r.text[:5000])
r=g("https://www.magentasport.de/programm"); t=r.text
for w in ("Iserlohn","Augsburg","Eisb","EuroLeague","2027-01-02","02.01","event"):
    i=[m.start() for m in re.finditer(w,t)]; print("WORT",w,len(i)); 
    for k in i[:2]: print("    ",re.sub(r"\s+"," ",t[max(0,k-500):k+500]))
print("TAGS",{x:len(re.findall("<"+x+"[ >]",t)) for x in ("template","main","section","article","svg","script","style","a")})
for d in (0,1,2):
    dd=(datetime.now()+timedelta(days=d)).strftime("%d-%m-%Y"); r=g(f"https://tvheute.at/part/channel-shows/partial/dazn/{dd}")
    if r is None or not r.ok: continue
    b=BeautifulSoup(r.text,"html.parser"); l=b.select(".title-col"); print("DAZN",dd,len(l))
    for x in b.find_all("tr")[:60] or l[:60]:
        u=x.select_one(".duration-wrapper") if hasattr(x,"select_one") else None; print("  ",(u.get("data-start"),u.get("data-stop")) if u else None,"|",re.sub(r"\s+"," ",x.get_text(" ",strip=True))[:170])
