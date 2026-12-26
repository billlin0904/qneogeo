"""Small conditional timing policy, based only on past and current RAM."""
from functools import lru_cache
from pathlib import Path
import torch as t
from torch import nn
from cue19 import NAMES,FIELDS

B19=Path(__file__).resolve().parent
class Clock(nn.Module):
    def __init__(self):
        super().__init__()
        self.register_buffer('mean',t.zeros(len(FIELDS)))
        self.register_buffer('std',t.ones(len(FIELDS)))
        self.shared=nn.Sequential(nn.Linear(len(FIELDS),48),nn.Tanh(),nn.Linear(48,32),nn.Tanh())
        self.actor=nn.Linear(32,len(NAMES))
        self.critic=nn.Linear(32,1)
    def forward(self,x):
        h=self.shared(((x-self.mean)/self.std).clamp(-5,5))
        return self.actor(h),self.critic(h).squeeze(-1)
@lru_cache(maxsize=1)
def load19():
    # Creating a module must not advance the base controller's random stream.
    with t.random.fork_rng(devices=[]):
        net=Clock()
        net.load_state_dict(t.load(B19/'timing19.pt',map_location='cpu',weights_only=True))
        return net.eval()
@t.inference_mode()
def decision(features):
    return int(load19()(t.tensor(features,dtype=t.float32))[0].argmax())
