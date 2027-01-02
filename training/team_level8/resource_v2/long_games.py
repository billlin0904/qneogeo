"""Last-stock decision games. Opponent columns are empirical strata, not forced P2 pads."""
from actions_v2 import *
import numpy as np
COLS=('rush','strike','air','wait')
def rows():
 check={a['pad']:a for f in (ROOT/'recheck').glob('*.jsonl') for a in map(json.loads,f.read_bytes().splitlines())}
 data=[];pads=set()
 for f in sorted((ROOT/'branches').glob('*/rows.jsonl')):
  for r in map(json.loads,f.read_bytes().splitlines()):
   s=r['st']
   assert s['key']==key(s) and s['src'] in (TRAIN if s['split']=='fit' else VALID)
   assert [a['action'] for a in r['arms']]==names(s)
   assert len({a['sha'] for a in r['arms']})==1
   for a in r['arms']:
    p=a['pad']
    assert p not in pads and check[p]['hash']==sha(ROOT/'branches'/p)
    pads.add(p)
    a['opening']=check[p]['opening']
    a['reward']=utility(a)
   data.append(r)
 assert pads==set(check)
 assert sorted((r['st'] for r in data),key=lambda s:(s['src'],s['frame']))==sorted(read(ROOT/'plan.json'),key=lambda s:(s['src'],s['frame']))
 return data

def utility(a):
 if a['end']=='clear':return 1.
 if a['end']=='out':return 0.
 outcome=.5+.5*((a['h']>a['q'])-(a['h']<a['q']))
 health=.5+(a['next_hp']-a['next_oh'])/208.
 # Marginal value of the first usable bar exceeds that of surplus stock.
 reserve=1.-.5**a['next_s']
 opportunity=.5 if a['opening'] is None else float(a['opening']['stock']>0)
 return .65*outcome+.14*health+.12*reserve+.09*opportunity

def build(data):
 from games_meter import game
 fit=defaultdict(list);out={}
 for r in data:
  if r['st']['split']=='fit':fit[key(r['st'])].append(r)
 assert len(fit)==18
 def pay(rs):
  return np.array([[a['reward'] for a in r['arms']] for r in rs])
 for k,rs in sorted(fit.items()):
  acts=names(rs[0]['st'])
  assert all(names(r['st'])==acts for r in rs)
  alt=fit[k.rsplit('/',1)[0]+('/last' if k.endswith('/multi') else '/multi')]
  raw=pay(rs)
  # Pool across stock strata of the same fighter/context only, then smooth
  # sparsely observed response types with 3 pseudo-observations.
  base=(raw.sum(0)+3*pay(alt).mean(0))/(len(rs)+3)
  # Same stratum for all arms. Unknown or hit-stunned responses stay
  # in the overall prior only. Never use the future response for inference.
  counts=[];columns=[]
  for col in COLS:
   ids=[i for i,r in enumerate(rs) if r['arms'][0]['obs']==col]
   counts.append(len(ids));columns.append((3*base+raw[ids].sum(0))/(3+len(ids)))
  M=np.array(columns).T
  def put(name,n):
   fit=game(M[:n])
   out[name]=dict(actions=acts[:n],M=M[:n].tolist(),columns=COLS,support=counts,
            n=len(rs),mean=raw.mean(0)[:n].tolist(),**fit)
  put(k,len(acts))
  if 'formation' in acts:put(k+'/short',2)
 return out

if __name__=='__main__':
 data=rows()
 games=build(data)
 save(ROOT/'games.json',dict(tables=games,hashes={p.parent.name:sha(p) for p in (ROOT/'branches').glob('*/rows.jsonl')}))
 for k,t in games.items():print(k,t['n'],t['support'],np.round(t['p'],2),np.round(t['mean'],3))
 print('trajectories',Counter(a['end'] for r in data for a in r['arms']))
