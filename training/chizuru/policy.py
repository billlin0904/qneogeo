"""Chizuru v0.1. A causal temporal CNN chooses among validated physical options."""
from collections import deque
from lab import *
from options import BASIC, ROUTES, Option
import torch
from torch import nn
import numpy as np

NAMES=list(BASIC)+[k for k in ROUTES if k!='slide']
HISTORY=16
FREE={0,1,2,21,22,23,24,45,46,47}
AIR={84,85,93,94,102,103,111,112,117,120,121,122,123,124}

def catalogue(folder):
    data=json.loads((folder/'verified.json').read_bytes())
    assert all(digest(ROOT/k)==v for k,v in data['sha'].items())
    assert digest(folder/'trials.csv')==data['trials']
    assert all(data['verified'][n] for n in NAMES if n in ROUTES)
    return data['verified']

def choices(m,verified):
    r,a,b=m.r,m.me,m.them
    d=m.gap()
    air=signed(r,b+38)<signed(r,a+38)-5
    corner=min(abs(signed(r,b+24)-32),abs(signed(r,b+24)-736))
    meter=r[a+0x1e2]>0
    foe=r[b+112]
    # A matchup gate follows the actual ROM character, not the starting seat.
    ok={'block_low','block_high'}
    if d>36:ok.add('walk')
    if d>88:ok.add('dash')
    if 66<=d<=170:ok.add('jump_c')
    if d<=125:ok.add('kick')
    if d<=116:ok.add('poke')
    if d<=105:ok.add('sweep')
    if 92<=d<=235:ok.add('clone')
    if 78<=d<=165:ok.add('reflect')
    if d<=78 or (air and d<=125):ok.add('dp')
    if not air and r[b+0x1d7]==0:
        # Keep the spacing at the tested point for long juggle routes.
        limits={'quick':83,'low_dp':40,'mid_clone':52,'kick_clone':36,
                'wall_clone':34,'low_seal':40,'seal':52,'wall_seal':34,'formation':32}
        for name,cap in limits.items():
            if foe not in verified[name] or d>cap:continue
            if ROUTES[name]['meter']=='1' and not meter:continue
            if name.startswith('wall_') and corner>4:continue
            if name=='formation' and corner<190:continue
            ok.add(name)
        # Upgrade the matching starter when a confirmed super is affordable.
        for plain,super_move in [('low_dp','low_seal'),('mid_clone','seal'),('wall_clone','wall_seal')]:
            if super_move in ok:ok.discard(plain)
    return np.asarray([n in ok for n in NAMES],dtype=bool)

def features(m):
    r,a,b=m.r,m.me,m.them
    own=word(r,a+114); opp=word(r,b+114)
    y=signed(r,a+38)-signed(r,b+38)
    d=m.gap()
    return np.asarray([d/200,(d<45),(d<90),min(1,max(-1,y/90)),hp(r,a)/104,hp(r,b)/104,
        min(1,r[a+0x1e2]),min(1,r[b+0x1e2]),bcd(r[0xa83b])/60,
        min(abs(signed(r,b+24)-32),abs(signed(r,b+24)-736))/352,
        min(abs(signed(r,a+24)-32),abs(signed(r,a+24)-736))/352,
        own in FREE,26<=own<=38,80<=own<=225,own>=250,
        opp in FREE,opp==1,opp in (45,46,47),opp in (21,22,23),26<=opp<=38,
        opp in AIR,80<=opp<128,128<=opp<=225,opp>=250,
        0<r[a+0x125]<128,0<r[b+0x125]<128],dtype=np.float32)

class Net(nn.Module):
    def __init__(self):
        super().__init__()
        self.conv=nn.Sequential(nn.Conv1d(26,32,3,padding=1),nn.SiLU(),
                        nn.Conv1d(32,32,5,stride=2,padding=2),nn.SiLU(),nn.Flatten())
        self.body=nn.Sequential(nn.Linear(256+26,96),nn.LayerNorm(96),nn.SiLU())
        self.actor=nn.Linear(96,len(NAMES))
        self.critic=nn.Linear(96,1)
        nn.init.orthogonal_(self.actor.weight,0.03)
        nn.init.zeros_(self.actor.bias)
    def forward(self,x,allowed):
        f=self.body(torch.cat([self.conv(x.transpose(1,2)),x[:,-1]],1))
        return self.actor(f).masked_fill(~allowed,-1e8),self.critic(f).squeeze(-1)

def complete(m):
    r=m.r
    return not hp(r,m.me) or not hp(r,m.them) or (r[0xa83a]==r[0xa83b]==0)

class Driver:
    """An option is selected once. Check the confirm against the RAM *before* the next input."""
    def __init__(self,m,verified):
        self.m=m
        self.history=deque([features(m)]*HISTORY,maxlen=HISTORY)
        self.verified=verified
        self.current=None
        self.frames=0
        self.name='ready'
        self.last=None
        self.events=[]
        self.cue=''
    def observe(self):
        return np.stack(self.history),choices(self.m,self.verified)
    def poll(self):
        m=self.m
        if self.current is not None:
            val=self.current.next(m)
            if val is not None:return val
            if self.current.cancelled:self.events.append('abort')
            self.current=None
        act=word(m.r,m.me+114)
        if act in FREE and not 0<m.r[m.me+0x125]<128:return None
        # Guard during forced recovery. No neural decision while locked.
        mask=64 if word(m.r,m.them+114) in AIR or signed(m.r,m.them+38)<signed(m.r,m.me+38)-6 else 96
        return mask if m.face() else flip(mask)
    def choose(self,i):
        self.name=NAMES[i]
        self.current=Option(self.m,self.name)
        self.events.append(self.name)
        return self.current.next(self.m)
    def tick(self,key):
        self.m.step(key)
        self.frames+=1
        self.history.append(features(self.m))
        return complete(self.m)

@torch.inference_mode()
def infer(net,ob,stochastic=True):
    x,legal=ob
    logits,value=net(torch.from_numpy(x[None]),torch.from_numpy(legal[None]))
    probs=logits.softmax(1)[0]
    index=int(torch.multinomial(probs,1) if stochastic else logits.argmax(1))
    return index, float(probs[index].log()),float(value[0]),probs.numpy()
