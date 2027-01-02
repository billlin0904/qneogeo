"""Compare spending when a commonly cancellable starter has connected.
No claim that every overlap can actually be cancelled at the observed distance."""
from assess import *
from itertools import groupby
def openings(d):
 data=raw(d)
 found=[]
 for g in read(d/'results.json'):
  first,last=g['first']-1,g['end']
  part=data[first:last]
  w=g['who']
  ids={27:{88,179},2:{209},15:{88,212}}[w]
  for j,r in enumerate(part):
   if not j or int(r['my_act']) not in ids or int(r['combo'])<2 or not int(r['opp_hp']):continue
   prev=part[j-1]
   if int(r['combo'])<=int(prev['combo']) or int(r['opp_hp'])>=int(prev['opp_hp']):continue
   start=part[max(0,j-52):j]
   if not any(int(row['my_act']) in {27:{97,98},2:{80,98},15:{97,106,107}}[w] for row in start):continue
   spend=next((p for p in part[j:j+40] if int(p['meter'])<int(r['meter']) and int(p['my_act']) in SPECS[w]),None)
   found.append(dict(who=w,n=g['round'],f=j+1,act=r['my_act'],stock=int(r['meter']),gap=r['gap'],hp=r['hp'],opp=r['opp_hp'],super40=int(bool(spend))))
 return found
def overview(dirs):
 rows=[dict(run=i,**z) for i,d in enumerate(dirs,1) for z in openings(d)]
 return rows,[[NAMES[w],len(g),sum(e['stock']==0 for e in g),sum(e['super40'] for e in g)] for w in ORDER for g in [[e for e in rows if e['who']==w]]]
if __name__=='__main__':
 for paths in (OLD,sorted(OUT.glob('lane*/attempt'))):
  print(overview(paths)[1])
