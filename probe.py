from pyventim import EventimCategory, EventimClient, EventimMarket
import collections
c=EventimClient(EventimMarket.GERMANY); n=0; pc=collections.Counter(); cities=collections.Counter(); shown=0; st=collections.Counter()
want=("Tim Fischer","Rudelsingen","Semino","Guildo","Ina M","BAP","Kings Of Floyd")
for g in c.product_groups(categories=[EventimCategory.CONCERTS],search_term="Köln"):
    n+=1; pc[(len(g.products),g.product_count if g.product_count<6 else '6+')]+=1; st[g.status]+=1
    ls=[(p.type_attributes.get('liveEntertainment')or{}) for p in g.products]
    for l in ls: cities[(l.get('location')or{}).get('city')]+=1
    if g.name.startswith(want):
        print(g.product_group_id,g.name,g.start_date,g.end_date,g.product_count,g.status,[(l.get('startDate'),(l.get('location')or{}).get('city'),(l.get('location')or{}).get('name'),p.status) for l,p in zip(ls,g.products)][:12])
    if shown<1: print(g.model_dump()); shown=1
print(n,pc.most_common(20),cities.most_common(12),st)
