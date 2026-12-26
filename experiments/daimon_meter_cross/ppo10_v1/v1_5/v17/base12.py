"""One decision per neutral window. Opponent observations are strictly causal."""
import json,numpy as np,torch as t
from pathlib import Path
from policy12 import actions
root=Path(__file__).resolve().parent

def classify(p):
    if 29<=p<=31:return 1
    if 35<=p<=37 or p in (21,22,23):return 2
    if p in (98,99,100):return 3
    if p in (3,4,7,8,11,12,15,16,17,18,122,123):return 4
    if p in (107,108,109):return 5
    if 80<=p<=81 or 51<=p<=56:return 6
    return 0 if p>=80 else None

class Band:
    def __init__(self,record):
        self.m=np.array(record['matrix'])
        self.n=np.maximum(0,np.array(record['pi']))
        self.n/=self.n.sum()
        self.c=np.zeros(self.m.shape[1])
        self.total=self.mass=0
        self.update()
    def update(self):
        n=self.c.sum();k=len(self.c)
        self.q=(self.c+.5)/(n+.5*k)
        br=np.eye(len(self.n))[np.argmax(self.m@self.q)]
        risk=max(0.,max((self.n-br)@self.m))
        self.lam=min(.45*n/(n+4)*abs(self.q-1/k).sum()/(2-2/k)*n/max(self.mass,1e-8),.04/max(risk,1e-8))
        self.pi=self.n+self.lam*(br-self.n)
        self.loss=max((self.n-self.pi)@self.m)
        assert self.loss<=.04000001 and abs(self.pi.sum()-1)<1e-7
    def see(self,j):
        self.mass=.85*self.mass+1
        self.c*=.85
        if j is not None:
            self.c[j]+=1
            self.total+=1
        self.update()

class Neutral:
    def __init__(self):
        self.data=json.loads((root/'nash12.json').read_text())
        assert self.data['actions']==actions
        self.cols=self.data['cols']
        self.bands=[Band(z) for z in self.data['bands']]
        self.key=None;self.pending=None;self.tag='PPO';self.k=0
        self.samples=None
    def observe(self,e,events):
        if self.pending is None:return
        band,age=self.pending
        p=e.p.animation
        j=classify(p)
        if p>=250:j=None
        if j is None and p<250 and age<31:
            self.pending=(band,age+1)
            return
        # Censored reactions only decay belief. Native CPU column proxies other observed attacks.
        if j is None and p<250:j=0
        b=self.bands[band]
        b.see(j);self.pending=None
        events.append('neutral_seen:'+str(band)+':'+('censored' if j is None else self.cols[j]))
        events.append('bayes12:%d:%.8f:%.8f'%(band,b.lam,b.loss))
    def choose(self,models,e,rng,events):
        _,d,p,g,y,h,k=e.hist[-1]
        base,model=models
        self.tag='PPO'
        if d in (0,1,2,21,22,23,46,47) and p in (0,1,2,21,22,23) and abs(y)<=3 and 30<=g<=148 and min(h,k)>0:
            if self.key!=e.p.character:
                self.key=e.p.character
                self.bands=[Band(z) for z in self.data['specific'].get(str(self.key),self.data['bands'])]
            self.k=int(g>55)+int(g>94);b=self.bands[self.k]
            if self.pending is None:self.pending=(self.k,0)
            if rng.random()<.5:
                probs=b.pi;self.tag='Nash'
            else:
                obs=e.obs()
                dist,v=model(t.tensor(obs[None]))
                probs=dist.probs[0].numpy()
            a=rng.choices(range(len(probs)),weights=probs,k=1)[0]
            if self.samples is not None and self.tag=='PPO':
                self.samples.append((obs,a,float(dist.logits[0,a]),float(v[0]),h-k))
            events.append('neutral_pick:'+str(self.k)+':'+self.tag+':'+str(round(b.lam,5)))
        else:
            probs=base(t.tensor(e.obs()[None]))[0].probs[0].numpy()
            a=rng.choices(range(10),weights=probs,k=1)[0]
        events.append('policy:'+actions[a])
        return a
