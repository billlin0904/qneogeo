"""Causal decision layer. The tables are solved offline. No opponent commands here."""
from moves import *
import json,numpy as np,torch
from torch import nn
import policy as base
from lab import digest,Match

NAMES=base.NAMES+NEW
INDEX={n:i for i,n in enumerate(NAMES)}
N=len(NAMES)
# Bayesian budget applies to the deviation from the Nash component only.
GAMMA,ALPHA,TAU,LMAX,EPS=.85,.5,4.,.45,.04
MIX=.35

class Book:
    def __init__(self,folder):
        self.folder=folder
        self.v=base.catalogue(ROOT/'runs/v01/check')
        self.clock=json.loads((folder/'clocks/clocks.json').read_bytes())
        obj=json.loads((folder/'games.json').read_bytes())
        assert all(digest(HERE/n)==v for n,v in obj['inputs'].items())
        assert obj['source']==digest(folder/'grid/branches.csv')
        self.tables=obj['tables']
        for t in self.tables.values():
            t['M']=np.asarray(t['M'])
            t['p']=np.asarray(t['p'])
            t['ix']=np.asarray([INDEX[x] for x in t['actions']])
            assert len(set(t['actions']))==len(t['actions']) and abs(t['p'].sum()-1)<1e-7
            assert max(t['M']@t['q'])-min(t['p']@t['M'])<1e-6
        assert len(self.clock)==152 and len(self.tables)==20

def blend(t,counts,valid):
    """Posterior only uses previously observed actions. Renormalize over legal rows."""
    p=t['p']*valid
    if p.sum()<1e-7:return None
    p=p/p.sum()
    M=t['M']
    q=(counts+ALPHA)/(counts.sum()+ALPHA*len(counts))
    v=M@q
    best=valid & (v>=v[valid].max()-1e-9)
    br=best/best.sum()
    risk=max(0.,float(np.max((p-br)@M)))
    raw=LMAX*counts.sum()/(counts.sum()+TAU)
    lam=min(raw,EPS/max(1e-12,risk))
    mixed=(1-lam)*p+lam*br
    return p,mixed,dict(q=q.round(5).tolist(),evidence=round(float(counts.sum()),5),
                lam=round(float(lam),7),risk=round(risk,7),capped=bool(lam<raw-1e-10),
                shift=round(float(.5*abs(mixed-p).sum()),7))

class Memory:
    """One observation per eligible decision. Unknowns and hitstun never become guards."""
    def __init__(self):
        self.counts={}
        self.updates=0
        self.pending=None
        self.log=[]
    def infer(self,k,t,valid):
        # Share observations between stock/position variants with the same response vocabulary.
        bucket=k.split('-')[0]
        c=self.counts.setdefault(bucket,np.zeros(len(t['columns'])))
        return blend(t,c,valid)
    def start(self,k,t,w):
        self.pending=(k,t['columns'],w)
    def see(self,act,age,foe):
        if not self.pending:return
        k,cols,w=self.pending
        if age>w+40:
            self.pending=None;return
        if age<w-2:return
        if 29<=act<=31:response='stand'
        elif 35<=act<=37:response='low'
        elif 3<=act<=19 or act in base.AIR:response='jump14' if age>11 and 'jump14' in cols else 'jump6'
        elif act in (128,129) and foe in (0,27):response='dp'
        elif 80<=act<128:response='jab' if act in (80,81,82,88,97) or 'rush' not in cols else 'rush'
        elif act in (45,46,47):response='rush'
        else:return
        if response not in cols:return
        c=self.counts[k.split('-')[0]]
        c*=GAMMA
        c[cols.index(response)]+=1.
        self.log.append((k,response,age,act))
        self.updates+=1
        self.pending=None

class Model(base.Net):
    def __init__(self,init=False):
        super().__init__()
        if init:
            old_model=torch.load(ROOT/'runs/v01/model/chizuru_ppo.pt',map_location='cpu',weights_only=True)
            assert old_model['actions']==base.NAMES and old_model['policy']==digest(ROOT/'policy.py')
            self.load_state_dict(old_model['model'])
        # The feature extractor is warm-started. Train fresh action and value heads.
        self.actor=nn.Linear(96,N);self.critic=nn.Linear(96,1)
        nn.init.orthogonal_(self.actor.weight,.03)
        nn.init.zeros_(self.actor.bias)
    def forward(self,x,allowed,prior):
        logits,value=super().forward(x,allowed)
        mass=prior.sum(-1,keepdim=True)
        # Keep the exact mixture in BOTH sampling and PPO log probabilities.
        return (1.-mass)*logits.softmax(-1)+prior,value

@torch.inference_mode()
def predict(net,ob):
    x,mask_,prior=ob
    p,v=net(*(torch.from_numpy(y[None]) for y in ob))
    return p[0].numpy(),float(v[0])

def zone_for(d):
    if d<=35:return 'close'
    if 88<=d<=118:return 'jump'
    if 119<=d<=164:return 'mid'
    if 165<=d<=207:return 'far'
    return ''

class Driver(base.Driver):
    def __init__(self,m,book):
        super().__init__(m,book.v)
        self.book=book
        self.memory=Memory()
        self.wake=0
        self.last_game={}
        self.ctx=''
        self.last_choice=0
    @property
    def updates(self):return self.memory.updates
    def poll(self):
        m=self.m
        if self.current is not None:
            val=self.current.next(m)
            if val is not None:return val
            a=self.current;self.current=None
            if a.cancelled:self.events.append('abort')
            # Only arm calibrated normal wake after a confirmed sweep, never on tech roll/whiff.
            if (a.name=='sweep' and a.t==53 and a.hits and not a.cancelled
                and word(m.r,m.them+114)==307 and word(m.r,m.me+114)==0 and m.gap()<=100):
                side=int(edge(m)<=5)
                key=f'{m.r[m.them+112]}:{m.side}:{side}'
                if key in self.book.clock:self.wake=self.book.clock[key][0]
        if word(m.r,m.me+114) in base.FREE and not 0<m.r[m.me+0x125]<128:return None
        self.wake=0
        return guard(m)
    def observe(self):
        m=self.m;r=m.r;foe=r[m.them+112]
        d=m.gap();meter=r[m.me+0x1e2]>0
        legal=np.zeros(N,bool)
        legal[:len(base.NAMES)]=base.choices(m,self.book.v)
        prior=np.zeros(N,np.float32)
        self.delta=np.zeros(N,np.float32)
        self.last_game={};self.ctx=''
        z='wake' if self.wake else zone_for(d)
        grounded=(abs(signed(r,m.them+38)-signed(r,m.me+38))<=5 and not r[m.them+0x1d7])
        if z and foe<38 and (self.wake or (grounded and word(r,m.them+114)<250)):
            k=table_key(z,edge(m)<=5,meter)
            t=self.book.tables[k]
            if self.wake:legal[:]=False
            valid=np.array([n not in old.ROUTES or foe in self.book.v[n] for n in t['actions']])
            legal[t['ix'][valid]]=True
            game=self.memory.infer(k,t,valid)
            if game is not None:
                p,mixed,info=game
                prior[t['ix']]=MIX*mixed
                self.delta[t['ix']]=MIX*(mixed-p)
                self.ctx=k;self.last_game={'table':k,**info}
        assert legal.any() and not prior[~legal].any()
        return np.stack(self.history),legal,prior
    def choose(self,i):
        self.name=NAMES[i];self.events.append(self.name)
        self.last_choice=self.frames
        self.memory.pending=None
        if self.ctx and self.name in self.book.tables[self.ctx]['actions']:
            self.memory.start(self.ctx,self.book.tables[self.ctx],self.wake)
        self.current=Action(self.m,self.name,self.wake)
        self.wake=0
        key=self.current.next(self.m)
        assert key is not None
        return key
    def tick(self,key):
        done=super().tick(key)
        if not done and self.memory.pending:
            self.memory.see(word(self.m.r,self.m.them+114),self.frames-self.last_choice,self.m.r[self.m.them+112])
        return done
def edge(m):
    x=signed(m.r,m.them+24)
    return min(abs(x-32),abs(x-736))
def hashes(folder):
    return {str(p.relative_to(ROOT)):digest(p) for p in [HERE/'strategy.py',HERE/'moves.py',ROOT/'policy.py',
        ROOT/'options.py',ROOT/'lab.py',ROOT/'wake01/link.py',ROOT/'wake01/oki.py',ROOT/'v02/routes.py',
        folder.resolve()/'games.json',folder.resolve()/'clocks/clocks.json',ROOT/'runs/v01/check/verified.json']}
def load(folder):
    data=torch.load(folder/'model/chizuru_ppo.pt',map_location='cpu',weights_only=True)
    assert data['actions']==NAMES and data['hashes']==hashes(folder)
    net=Model();net.load_state_dict(data['model'])
    return net.eval(),Book(folder)
