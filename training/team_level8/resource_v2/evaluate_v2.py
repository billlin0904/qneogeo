"""Audit every cold start from post-input frames. No input to the policy."""
from shared import *
sys.path.append(str(TEAM/'resource_v1'))
import assess as au
from confirm_meter import openings
from actions_v2 import names
import math
def folder(arm,d):
 return source(d) if arm=='base' else ROOT/'local'/arm/f'd{d:03d}'
def getlog(p):
 return [json.loads(l) for l in p.read_bytes().splitlines()] if p.exists() else []
def summarize_frames(p,data):
 games=read(p/'results.json');ev=getlog(p/'meter.jsonl')
 choices=[z for z in ev if z['event']=='choice']
 hands=[];spends=[];prev=None
 for g in games:
  n,w=g['round'],g['who'];part=data[g['first']-1:g['end']]
  assert len(part)==g['frames'] and int(part[-1]['hp'])==g['hp'] and int(part[-1]['opp_hp'])==g['enemy_hp']
  s=[int(r['meter']) for r in part]
  prior=next((e['st']['s'] for e in choices if e['n']==n and e['f']==1),s[0])
  if prev and prev['stage']==g['stage'] and prev['who']!=w:
   hands.append(dict(n=n,who=prev['who'],into=w,end=prev['stock'],received=prior))
  prev=dict(g,stock=s[-1])
  for i,now in enumerate(s):
   before=s[i-1] if i else prior
   if now>=before:continue
   x=int(part[i]['my_act']);kind=au.use(w,x)
   j=i
   allowed={27:set(range(160,169)),15:set(range(176,196)),2:{156,157,158,159,195,196,197,198,*range(169,177)}}[w] if kind=='super' else {x}
   while j+1<len(part) and int(part[j+1]['my_act']) in allowed and j-i<420:j+=1
   loss=(int(part[i-1]['opp_hp']) if i else g['start_hp'][1])-int(part[j]['opp_hp'])
   chain=int(part[i-1]['combo']) if i else 0
   peak=max(int(z['combo']) for z in part[i:j+1])
   hit=loss>0 and (peak>chain or loss>=5 or int(part[j]['opp_hp'])==0)
   spends.append(dict(n=n,f=i+1,who=w,stock=before,act=x,kind=kind,prior_hits=chain,damage=loss,hit_proxy=int(hit),near_choice=''))
 return dict(games=games,spends=spends,hands=hands,choices=choices)
def audit(arm,d):
 p=folder(arm,d)
 data=au.raw(p);stats=summarize_frames(p,data);fin=read(p/'finish.json')
 assert fin['frames']==sha(p/'frames.csv')
 assert all(int(r['frame'])==i+1 and not int(r['p2']) for i,r in enumerate(data))
 assert fin['delay']==d and read(source(d)/'finish.json')['opening']==fin['opening']
 assert fin['rounds']==len(stats['games'])
 assert fin['clear'] or stats['games'][-1]['points'][1]==3
 log=getlog(p/'meter.jsonl')
 if arm!='base':
  entries=getlog(p/'entries.jsonl')
  assert len(entries)==fin['rounds']
  for a,g in zip(entries,stats['games']):
   s=a['st'];assert (s['who'],s['foe'],[s['hp'],s['oh']])==(g['who'],g['cpu'],g['start_hp'])
  for z in stats['hands']:assert entries[z['n']-1]['st']['s']==z['received']
 for z in stats['choices']:
  s=z['st']
  assert s['s']>0 and min(z['prob'])>=-1.e-8 and abs(sum(z['prob'])-1)<1.e-5
  assert z['risk']*z['scale']<=.04000001
  if arm in ('long','guarded'):
   assert z['name'] in names(s)
   b=stats['games'][z['n']-1]['first']+z['f']-2
   if z['f']>1:assert int(data[b-1]['meter'])==s['s']
   if not (s['ctx']=='space' and z['name']=='save'):
    assert data[b]['action']=='meter2/'+z['name'],(d,b,z['name'],data[b]['action'])
   if s['ctx']=='confirm':
    assert s['x'] in STARTERS[s['who']] and int(data[b-1]['combo'])==1
    assert b>0 and int(data[b-1]['opp_hp'])<int(data[b-2]['opp_hp'])
 for a in stats['spends']:
  if arm in ('long','guarded') and a['kind']=='super':
   prior=next((z for z in reversed(stats['choices']) if z['n']==a['n'] and 0<=a['f']-z['f']<=44 and z['name'] in ('cash','formation')),None)
   if prior and a['prior_hits']>=2:a['near_choice']=prior['name']
 stats['openings']=openings(p)
 stats['finish']=fin;stats['observed']=[z for z in log if z['event']=='observe']
 stats['follow']=[z for z in log if z['event']=='follow']
 return stats

def summary(samples,w=None):
 def select(k):
  return [a for stats in samples for a in stats[k] if w is None or (a['st']['who'] if k=='choices' else a['who'])==w]
 games=select('games');spends=select('spends');events=select('openings')
 supers=[a for a in spends if a['kind']=='super'];dec=select('choices')
 return dict(loops=len(samples),clear=sum(z['finish']['clear'] for z in samples),
  rounds=len(games),wins=sum(a['outcome']=='W' for a in games),uses=len(supers),
  hit=sum(a['hit_proxy'] for a in supers),costs=dict(Counter(a['kind'] for a in spends)),
  last_costs=dict(Counter(a['kind'] for a in spends if a['stock']==1)),
  windows=len(events),dry=sum(a['stock']==0 for a in events),converted=sum(a['super40'] for a in events),
  n=len(dec),bayes=len(select('observed')),positive=sum(z['lam']>0 for z in dec),cap=sum(z['scale']<1 for z in dec),
  choices=dict(Counter(z['name'] for z in dec)),last=dict(Counter(z['st']['ctx']+'/'+z['name'] for z in dec if z['st']['s']==1)),
  confirm_cast=sum(a['near_choice'] in ('cash','formation') and a['prior_hits']>=2 for a in supers))
if __name__=='__main__':
 for arm in sys.argv[1:]:
  data=[]
  for d in TEST:
   p=folder(arm,d)
   if not (p/'finish.json').exists():continue
   data.append(audit(arm,d))
  print(arm,summary(data))


