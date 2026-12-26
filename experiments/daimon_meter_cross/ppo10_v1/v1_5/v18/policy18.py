"""One-step guard PPO. An observed hit type is a lookup statistic, not a CPU key."""
from pathlib import Path
import torch as t
from torch import nn
from torch.distributions import Categorical
from functools import lru_cache
import hashlib,json
B=Path(__file__).resolve().parent
def encode(v,stage,dy,gap,low):
    n=max(v['n'],1)
    return [v['upper']/n,v['mid']/n,v['low']/n, min(n/8,1),float(stage>1),
            max(-1,min(1,dy/80)),min(1,gap/160),float(low)]
class Agent(nn.Module):
    def __init__(self):
        super().__init__()
        self.body=nn.Sequential(nn.Linear(8,24),nn.Tanh(),nn.Linear(24,16),nn.Tanh())
        self.pi=nn.Linear(16,2);self.v=nn.Linear(16,1)
    def forward(self,x):
        z=self.body(x)
        return Categorical(logits=self.pi(z)),self.v(z).squeeze(-1)
@lru_cache(None)
def load():
    ck=t.load(B/'guard18.pt',map_location='cpu',weights_only=True)
    raw=(B/'defense18.json').read_bytes()
    assert hashlib.sha256(raw).hexdigest()==ck['table']
    net=Agent();net.load_state_dict(ck['state'])
    return net.eval(),{tuple(map(int,k.split(','))):v for k,v in json.loads(raw).items()}
@t.inference_mode()
def posture(v,stage,dy,gap,low):
    z=t.tensor(encode(v,stage,dy,gap,low),dtype=t.float32)
    net=load()[0];logits=net.pi(net.body(z))
    return int(logits.argmax().item())
