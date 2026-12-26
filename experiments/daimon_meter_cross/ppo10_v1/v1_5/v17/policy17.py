"""One-step contextual PPO over the paired FBNeo response table."""
from pathlib import Path
from functools import lru_cache
from schema17 import ROWS,COLS
import json
import numpy as np
import torch as t
from torch import nn
from torch.distributions import Categorical
B=Path(__file__).resolve().parent
@lru_cache(None)
def table():
    data=json.loads((B/'jump17.json').read_text())
    assert tuple(data['rows'])==ROWS and tuple(data['cols'])==COLS
    return data['bank']
def encode(spec,stock,q):
    m=np.asarray(spec['matrix'])
    return np.asarray([stock,(spec['reach']-55)/10,(spec['late'][0]-17)/3,(spec['late'][1]-12)/2,
                       *q,*((m@q-.5)*3),*((m.min(axis=1)-.5)*3),*spec['pi']],dtype=np.float32)
class Agent(nn.Module):
    def __init__(self):
        super().__init__()
        self.feat=nn.Sequential(nn.Linear(4+len(COLS)+3*len(ROWS),48),nn.Tanh(),nn.Linear(48,32),nn.Tanh())
        self.actor=nn.Linear(32,len(ROWS));self.critic=nn.Linear(32,1)
    def forward(self,x):
        h=self.feat(x)
        return Categorical(logits=self.actor(h)),self.critic(h).squeeze(-1)
@lru_cache(None)
def trained():
    ck=t.load(B/'jump17.pt',map_location='cpu',weights_only=True)
    assert ck['rows']==ROWS and ck['cols']==COLS
    model=Agent();model.load_state_dict(ck['state']);return model.eval()
def blend(spec,stock,b,u):
    with t.inference_mode():
        ppo=trained()(t.from_numpy(encode(spec,stock,b.q)))[0].probs.numpy().astype(float)
    # Same per-column risk limit as the v1.6 counter selector.
    new=.6*b.pi+.4*ppo/ppo.sum()
    loss=max(0.,float(max((b.n-new)@b.m)))
    pi=b.n+min(1.,.04/max(loss,1e-12))*(new-b.n)
    risk=max(0.,float(max((b.n-pi)@b.m)))
    assert abs(pi.sum()-1)<1e-7 and min(pi)>=-1e-8 and risk<=.040001
    def sample(p):return ROWS[min(len(ROWS)-1,int(np.searchsorted(p.cumsum(),u,side='right')))]
    return sample(pi),sample(b.n),sample(b.pi),risk,pi

