"""Shared observation, policy priors, risk budget, no opponent controls."""
from meter_moves import *
import numpy as np
GAMMA=.85
EPS=.04
def load_tables():
 tables=read(OUT/'games.json')['tables']
 for k,t in tables.items():
  p,M,q=(np.asarray(t[x]) for x in ('p','M','q'))
  assert t['columns']==list(COLS) and abs(p.sum()-1)<1e-8 and p.min()>=0
  assert max(M@q)-min(p@M)<1e-6
  t.update(p=p,M=M)
 return tables

def priors(st,t,counts):
 # Identity-independent response observations, discounted Dirichlet posterior.
 n=counts.sum()
 q=(counts+.5)/(n+2)
 p,M=t['p'],t['M']
 ev=M@q;best=ev>=max(ev)-1e-8
 lam=.45*n/(4+n)
 prior=p*(1-lam)+best*lam/best.sum()
 ids=np.array([OPTIONS.index(a) for a in t['actions']])
 # A nonzero floor lets the PPO actor sample non-support actions.
 bias=np.full(len(OPTIONS),-1.e4)
 bias[ids]=np.log(.5*prior+.5/len(ids))
 w=st['who']
 from response_game import intent
 values=[st['hp']/104,st['oh']/104,st['s']/CAP[w],st['os']/5,
     st['s']==1,st['s']==CAP[w],st['gauge']/128,st['ogauge']/128,
     st['activated']==1,st['omax']==1,st['g']/260,st['edge']/220,
     st['carry']/5,st['left']/2,st['clock']/60,st['guard']/128,
     *[st['ctx']==c for c in ('close','space','defend')],
     *[intent(st['y'])==a for a in COLS],*q,lam]
 values+=list(np.exp(bias))
 return np.array(values,dtype=np.float32),bias.astype('f'),q,prior,lam,ids

def safe(t,prior,actor):
 p,M=t['p'],t['M']
 raw=.45*prior+.55*actor
 risk=max(0.,float(max((p-raw)@M)))
 scale=min(1.,EPS/max(risk,1e-12))
 out=p+(raw-p)*scale
 assert max((p-out)@M)<=EPS+1e-7
 return out/out.sum(),risk,scale
