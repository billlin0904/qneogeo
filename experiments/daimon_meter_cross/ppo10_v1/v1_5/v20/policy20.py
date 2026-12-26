"""Contextual PPO and a bounded, evidence-based blend with the Nash row strategy."""
from options20 import ROOT,ROWS,COLS,context,facts
from base12 import Band
from functools import lru_cache
import json,hashlib
import numpy as np
import torch as t
from torch import nn

@lru_cache(None)
def bank():
    ob=json.loads((ROOT/'game20.json').read_bytes())
    assert tuple(ob['rows'])==ROWS and tuple(ob['cols'])==COLS
    return ob['tables']

def table(ch,ex,act,ctx,lev):
    db=bank()
    for k in (f'{ch}.{ex}.{act}/{ctx}',ctx+'/'+lev,ctx,'all'):
        if k in db:return k,db[k]
    raise KeyError(ctx)
def features(g,lev,first,last,multi,q,m):
    return [g/128,first/20,last/45,float(multi),float(lev=='mid'),float(lev=='low'),
        *q,*((np.array(m)-.5)*10).ravel()]
class Policy(nn.Module):
    def __init__(self):
        super().__init__()
        self.net=nn.Sequential(nn.Linear(26,48),nn.Tanh(),nn.Linear(48,32),nn.Tanh())
        self.policy=nn.Linear(32,4);self.value=nn.Linear(32,1)
    def forward(self,x):
        z=self.net(x)
        return self.policy(z),self.value(z).squeeze(-1)
@lru_cache(None)
def agent():
    z=t.load(ROOT/'ppo20.pt',weights_only=True,map_location='cpu')
    assert z['source']==hashlib.sha256((ROOT/'game20.json').read_bytes()).hexdigest()
    with t.random.fork_rng(devices=[]):
        m=Policy();m.load_state_dict(z['model'])
    return m.eval()
def adapt(b,counts,mass,total):
    b.c=counts.copy();b.mass=mass;b.total=total;b.update()
@t.inference_mode()
def mix(b,g,lev,first,last,multi):
    x=t.tensor(features(g,lev,first,last,multi,b.q,b.m),dtype=t.float32)
    pp=t.softmax(agent()(x)[0],-1).numpy().astype(float)
    # Recheck the entire mixture, not just the Bayesian component.
    proposal=.62*b.pi+.38*pp
    risk=max(0.,float(max((b.n-proposal)@b.m)))
    pi=b.n+min(1.,.04/max(risk,1e-10))*(proposal-b.n)
    pi=np.maximum(pi,0);pi/=pi.sum()
    risk=max(0.,float(max((b.n-pi)@b.m)))
    assert risk<=.040001
    return pi,risk
