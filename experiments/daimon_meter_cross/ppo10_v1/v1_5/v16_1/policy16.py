"""PPO over observed combat opportunities. All per-cell outcomes stay offline."""
from options16 import *
import numpy as np
import torch as t
from torch import nn
from torch.distributions import Categorical
from functools import lru_cache
N=len(ACT)
K=max(map(len,COLS.values()))
def encode(ctx,stock,q,moves,matrix):
    # Public context, posterior and action expectations. No selected opponent command.
    x=np.zeros(len(ROWS)+1+K+2*N,dtype='float32')
    x[list(ROWS).index(ctx)]=1
    x[len(ROWS)]=stock
    x[len(ROWS)+1:len(ROWS)+1+len(q)]=q
    ids=np.array([ACT.index(m) for m in moves])
    x[-2*N+ids]=1
    x[-N+ids]=np.clip((matrix@q-.5)*6,-3,3)
    return x
class Policy(nn.Module):
    def __init__(self):
        super().__init__()
        self.body=nn.Sequential(nn.Linear(len(ROWS)+1+K+2*N,64),nn.Tanh(),nn.Linear(64,48),nn.Tanh())
        self.actor=nn.Linear(48,N)
        self.critic=nn.Linear(48,1)
    def forward(self,x):
        z=self.body(x);mask=x[..., -2*N:-N]>0
        return Categorical(logits=self.actor(z).masked_fill(~mask,-1e8)),self.critic(z).squeeze(-1)
@lru_cache(None)
def tables():return json.loads((ROOT/'tactical.json').read_text())
@lru_cache(None)
def trained():
    ck=t.load(ROOT/'counter_ppo.pt',map_location='cpu',weights_only=True)
    assert ck['actions']==ACT
    p=Policy();p.load_state_dict(ck['model']);return p.eval()

