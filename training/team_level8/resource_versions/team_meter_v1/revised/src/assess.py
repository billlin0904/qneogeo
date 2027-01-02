"""Post-run audit from pad/ACT logs; the examiner is not imported by live play."""
from sense import *
import csv,struct,collections
from collections import Counter
from meter_moves import actions
import numpy as np
SPECS={
 27:{160:'八稚女'},
 2:{156:'地獄極樂落',195:'地獄極樂落起手',197:'嵐之山'},
 15:{182:'MAX 零技之礎',194:'MAX 三籟之布陣',176:'零技之礎',177:'零技之礎',186:'三籟之布陣',187:'三籟之布陣'}}
def use(w,x):
 if x in (57,58,59,60,61,62):return 'AB'
 if x==118:return 'CD'
 if x==77:return 'ABC'
 if x in SPECS[w]:return 'super'
 return 'other'
def select(rows,key):
 return [int(r[key]) for r in rows]
def meter_events(d):
 return [json.loads(s) for s in (d/'meter.jsonl').read_bytes().splitlines()] if (d/'meter.jsonl').exists() else []
def raw(d):
 with (d/'frames.csv').open(encoding='utf8') as f:return list(csv.DictReader(f))
def stats(d,final=True):
 rows=raw(d);games=read(d/'results.json')
 pad=(d/'p1.u16').read_bytes()
 assert len(rows)>0
 ev=meter_events(d);choices=[e for e in ev if e['event']=='choice']
 old=not (d/'meter.jsonl').exists()
 if final:
  fin=read(d/'finish.json')
  assert fin['played']==len(rows)==len(pad)//2
  assert list(struct.unpack('<%dH'%len(rows),pad))==select(rows,'p1')
  assert select(rows,'frame')==list(range(1,len(rows)+1)) and not any(select(rows,'p2'))
  assert len(games)==fin['rounds'] and (games[-1]['points'][1]==3 or fin['clear'])
  assert fin['wins']==sum(r['outcome']=='W' for r in games)
  manifest=read(d/'manifest.json')
  assert all(manifest['same_files'].values()) and manifest['exe']==sha(FC/'bin/fcadefbneo.exe')
  assert (d/'runtime/emu.log').read_text().strip().endswith('finished '+str(1099+len(rows)))
  for e in choices:
   assert abs(sum(e['prob'])-1)<1e-6 and e['risk']*e['scale']<=.0400001
   assert e['st']['s']>0 and e['name'] in actions(e['st'])
   b=games[e['n']-1]['first']+e['f']-2
   if e['name']!='bank':assert rows[b]['action']=='meter/'+e['name'],(b,e['name'],rows[b])
   if e['f']>1:assert int(rows[b-1]['meter'])==e['st']['s']
 spends=[];hands=[];prev=None
 for g in games:
  n,w=g['round'],g['who'];part=rows[g['first']-1:g['end']]
  assert len(part)==g['frames'] and select(part,'round_frame')==list(range(1,g['frames']+1))
  assert {int(r['who']) for r in part}=={w} and int(part[-1]['hp'])==g['hp'] and int(part[-1]['opp_hp'])==g['enemy_hp']
  s=select(part,'meter')
  # CSV is post-pad. A first-frame ABC consumes inherited meter before CSV frame 1.
  prior=next((e['st']['s'] for e in choices if e['n']==n and e['f']==1),s[0])
  if prev and g['stage']==prev['stage'] and prev['who']!=w:
   start=prev['end_s'];u=prev['who'];expected=stock_after(u,start)
   hands.append(dict(n=n,who=u,into=w,end=start,received=prior,expected=expected,match=int(prior==expected)))
  prev=dict(g,end_s=s[-1])
  for i in range(len(part)):
   before=s[i-1] if i else prior
   if s[i]>=before:continue
   x=int(part[i]['my_act'])
   typ=use(w,x)
   # Count hit evidence only during the continuous special animation.
   # Do not count damage before stock was spent, the next normal or chip alone.
   j=i
   allowed={27:set(range(160,169)),15:set(range(176,196)),2:{156,157,158,159,195,196,197,198,*range(169,177)}}[w] if typ=='super' else {x}
   while j+1<len(part) and int(part[j+1]['my_act']) in allowed and j-i<420:j+=1
   loss=(int(part[i-1]['opp_hp']) if i else g['start_hp'][1])-int(part[j]['opp_hp'])
   chain=int(part[i-1]['combo']) if i else 0
   peak=max(select(part[i:j+1],'combo'))
   confirmed=loss>0 and (peak>chain or loss>=5 or int(part[j]['opp_hp'])==0)
   key=next((e['name'] for e in reversed(choices) if e['n']==n and 0<=i+1-e['f']<=60 and
          ((typ=='super' and e['name'] in ('finish','formation')) or e['name'].upper()==typ)),None)
   spends.append(dict(n=n,f=i+1,stage=g['stage'],who=w,opp=g['cpu'],stock=before,cost=before-s[i],act=x,kind=typ,
       move=SPECS[w].get(x,typ),prior_hits=chain,peak=peak,damage=loss,hit_proxy=int(confirmed),near_choice=key or ''))
 return dict(games=games,spends=spends,hands=hands,choices=choices,updates=sum(e['event']=='observe' for e in ev),frames=len(rows))
def emit(path,items):
 if not items:return
 with path.open('x',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(items[0]))
  w.writeheader();w.writerows(items)
def status():
 for i in range(1,6):
  d=OUT/f'lane{i}/attempt'
  if not (d/'results.json').exists():continue
  ev=meter_events(d);g=read(d/'results.json')
  print(i,g[-1]['stage'],len(g),sum(a['outcome']=='W' for a in g),g[-1]['points'],g[-1]['enemy'],(d/'finish.json').exists(),dict(Counter(e['name'] for e in ev if e['event']=='choice')))
if __name__=='__main__':status()



