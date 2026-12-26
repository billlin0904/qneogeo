"""Neutral only. No opponent inputs or future states. Per-opponent bucket counts."""
import json
from pathlib import Path
import numpy as np
from runtime10 import labels,t
root=Path(__file__).parent

def classify(p,character,d=None):
    # Family proxies: confirmed throw, quick normal, both roll directions.
    if character==0 and p in (240,241) and d in (416,424):return 5
    if character==0 and p in (98,99):return 4
    if 29<=p<=31:return 0
    if 35<=p<=37:return 1
    if p in (45,46,47):return 2
    if p in (3,4,7,8,11,12,15,17,18,122,123):return 3
    if p in (80,81):return 4
    if p in (51,52,53,54,55,56):return 6
    if character==27 and p in (157,158,159):return 5
    if character in (0,27) and p in (128,129):return 7
    return None

class Band:
    def __init__(self,record):
        self.m=np.array(record['matrix'])
        self.n=np.maximum(0,np.array(record['pi']))
        self.n/=self.n.sum()
        self.c=np.zeros(8)
        self.total=self.mass=0
        self.update()
    def update(self):
        n=self.c.sum()
        self.q=(self.c+.5)/(n+4)
        br=np.eye(10)[np.argmax(self.m@self.q)]
        risk=max(0.,max((self.n-br)@self.m))
        self.lam=min(.45*n/(n+4)*abs(self.q-.125).sum()/1.75*n/max(self.mass,1e-8),.04/max(risk,1e-8))
        self.pi=self.n+self.lam*(br-self.n)
        assert max((self.n-self.pi)@self.m)<=.04000001
    def see(self,j):
        self.mass=.85*self.mass+1
        self.c*=.85
        if j is not None:
            self.c[j]+=1
            self.total+=1
        self.update()

class Neutral:
    def __init__(self):
        data=json.loads((root/'nash.json').read_text())
        assert data['actions']==labels
        self.cols=data['cols']
        self.bands=[Band(z) for z in data['bands']]
        self.pending=None
        self.tag='PPO'
        self.k=0
    def observe(self,e,events):
        if self.pending is None:return
        band,age=self.pending
        j=classify(e.p.animation,e.p.character,e.d.animation)
        # Allow delayed responses, but never attribute a later attack after
        # a clear hit, a backdash or a different special to this decision.
        p=e.p.animation
        interrupted=(p>=250 or 48<=p<=50 or 125<=p<=249 or 80<=p<=119)
        if j is None and not interrupted and age<31:
            self.pending=(band,age+1)
            return
        self.bands[band].see(j)
        self.pending=None
        events.append('neutral_seen:'+str(band)+':'+('other' if j is None else self.cols[j]))
    def choose(self,model,e,rng,events):
        _,d,p,g,y,h,k=e.hist[-1]
        probs=model(t.tensor(e.obs()[None]))[0].probs[0].numpy().astype(float)
        self.tag='PPO'
        if (d in (0,1,2,21,22,23,46,47) and p in (0,1,2,21,22,23)
                and abs(y)<=3 and 30<=g<=148 and min(h,k)>0):
            self.k=int(g>55)+int(g>94)
            band=self.bands[self.k]
            # Matrix rows were tested even outside PPO's preferred ranges.
            # Keep the Nash arm intact. Higher-priority live safety overrides still apply.
            if self.pending is None:
                self.pending=(self.k,0)
            if rng.random()<.5:
                probs=band.pi
                self.tag='Nash'
            events.append('neutral_pick:'+str(self.k)+':'+self.tag+':'+str(round(band.lam,5)))
        a=rng.choices(range(10),weights=probs,k=1)[0]
        events.append('policy:'+labels[a])
        return a

