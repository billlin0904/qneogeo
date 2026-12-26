"""v1.2 policy. Keep the legacy policy for non-neutral decisions."""
from pathlib import Path
import torch as t
from twelve import Twelve
from runtime10 import load_new as legacy
import focus
from spar import labels as old_labels,seq
from moves import command
root=Path(__file__).resolve().parent
actions=list(old_labels)+['early_d','ukemi_b']
def configure():
    focus.names=actions
    focus.moves=seq+[[0]*2+[144]*2+[0]*6+[512]*3+[0]*30,list(command('ukemi','B',1))]
def initialize():
    base=legacy()
    model=Twelve()
    for key in ('cnn','core'):
        getattr(model,key).load_state_dict(getattr(base,key).state_dict())
    with t.no_grad():
        model.head.weight[:10].copy_(base.head.weight)
        model.head.bias[:10].copy_(base.head.bias)
        for k,j in [(10,8),(11,2)]:
            model.head.weight[k].copy_(base.head.weight[j])
            model.head.bias[k].copy_(base.head.bias[j]-1.)
        model.v.weight.zero_();model.v.bias.zero_()
    configure()
    return model
def load_new(path=None):
    base=legacy()
    ck=t.load(path or root/'ppo12.pt',map_location='cpu',weights_only=True)
    assert ck['actions']==actions
    model=Twelve()
    model.load_state_dict(ck['model'])
    configure()
    return base,model.eval()

