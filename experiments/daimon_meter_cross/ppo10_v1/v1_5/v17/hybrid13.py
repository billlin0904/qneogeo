"""v1.3: distance-only ablation, one shared outstanding observation."""
from base12 import Neutral as V12,root
from old11 import Neutral as V11

class Neutral:
    def __init__(self):
        self.new=V12()
        self.old=V11()
        self.pending=None
        self.k=0
        self.tag='PPO'
        self.samples=None

    @property
    def bands(self):
        return self.new.bands[:2]+self.old.bands[2:]

    def observe(self,e,events):
        if self.pending is None:return
        k=self.pending[0]
        agent=self.old if k==2 else self.new
        agent.pending=self.pending
        agent.observe(e,events)
        self.pending=agent.pending
        if k==2 and self.pending is None:
            b=agent.bands[2]
            loss=max((b.n-b.pi)@b.m)
            events.append('bayes11:2:%.8f:%.8f'%(b.lam,loss))

    def choose(self,models,e,rng,events):
        _,d,p,g,y,h,k=e.hist[-1]
        far=(95<=g<=148 and d in (0,1,2,21,22,23,46,47) and
             p in (0,1,2,21,22,23) and abs(y)<=3 and min(h,k)>0)
        agent=self.old if far else self.new
        agent.pending=self.pending
        start=len(events)
        act=agent.choose(models[0] if far else models,e,rng,events)
        self.pending=agent.pending
        self.tag=agent.tag
        if events[start].startswith('neutral_pick:'):
            self.k=agent.k
            assert (self.k==2)==far
        return act
