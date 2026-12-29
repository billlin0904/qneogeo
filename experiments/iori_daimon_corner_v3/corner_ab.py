"""A v2 extension, with no access to P1 buttons, replay files or future state."""
import json
import random
from pathlib import Path

from policy import Corner
from escapes import context,Escape,COLS,Observation,options

ROOT=Path(__file__).resolve().parent
BUDGET=1.5  # same single-column HP budget as v2
def adapt(t,counts):
    p,M=t['p'],t['M']
    n=sum(counts)
    q=[(x+.5)/(n+len(counts)*.5) for x in counts]
    best=max(range(len(p)),key=lambda j:sum(u*v for u,v in zip(M[j],q)))
    risk=max([0.]+[sum(w*r[k] for w,r in zip(p,M))-M[best][k] for k in range(len(q))])
    raw=.45*n/(n+4)
    w=min(raw,BUDGET/risk) if risk else raw
    pi=[(1-w)*v+w*(j==best) for j,v in enumerate(p)]
    return dict(prior_p=p,counts=counts[:],q=q,br=t['actions'][best],
                risk=risk,raw=raw,weight=w,pi=pi)

class CornerAB(Corner):
    def __init__(self,seed,emit=None,table=None):
        super().__init__(seed,emit)
        cfg=json.loads((table or ROOT/'tables/policy.json').read_bytes())
        self.games=cfg['games']
        assert len(self.games)==6
        for k,t in self.games.items():
            assert t['actions']==options(k) and t['columns']==list(COLS)
            assert abs(sum(t['p'])-1)<1e-7 and abs(t['gap'])<1e-7
        self.ab_counts={k:[0.]*len(COLS) for k in self.games}
        self.pending_ab=self.escape=None
        self.rng_ab=random.Random(seed+980030)
        self.rest=0

    def update_ab(self,d):
        if self.pending_ab is None:return
        ctx,start,watch=self.pending_ab
        name=watch.step(d)
        if name is None:return
        h=self.ab_counts[ctx]
        if name in COLS:
            h[:]=[.85*v+int(COLS[j]==name) for j,v in enumerate(h)]
            self.seen+=1
        self.emit(dict(event='observe',frame=self.frame+1,origin=start,ctx=ctx,
                       label=name,act=d.animation,counts=h[:],seen=self.seen))
        self.pending_ab=None

    def select_ab(self,ctx,d,i):
        t=self.games[ctx]
        meta=adapt(t,self.ab_counts[ctx])
        u=self.rng_ab.random()
        for j,w in enumerate(meta['pi']):
            u-=w
            if u<0:break
        name=t['actions'][j]
        self.escape=Escape(ctx,name,d,i)
        self.pending_ab=(ctx,self.frame+1,Observation(ctx))
        # Clear only stale v2 follow-up state, retaining both memories and RNG streams.
        self.wait=self.lock=self.recent=0
        self.hop=self.probe=self.play=None
        self.rest=self.frame+25
        self.last=dict(event='choose',frame=self.frame+1,origin=self.frame+1,ctx=ctx,
                       cue='ab',gap=abs(d.x-i.x),x=i.x,act=d.animation,selected=name,
                       seen=self.seen,**meta)
        self.emit(self.last)

    def process(self,d,i,pad,stock,combo):
        if (d.character,i.character)!=(2,27) or max(i.hp,d.hp)>103:
            self.pending_ab=self.escape=None
            return super().process(d,i,pad)
        self.update_ab(d)
        ctx=context(d,i,stock,pad)
        # Meterless blocked j.D has no guard-cancel. Preserve v2's escape timing
        # there, including its smart hop; the no-stock tables are diagnostics.
        if ctx and ctx.startswith('jd_') and ctx.endswith('_0'):
            ctx=None
        if (ctx and self.pending_ab is None and self.pending is None and
            self.escape is None and not self.play and not self.probe and
            not self.lock and self.hop is None and self.frame>=self.rest):
            self.select_ab(ctx,d,i)
        if self.escape is not None:
            out=self.escape.tick(d,i,stock,combo)
            if out is not None:
                self.frame+=1
                self.prev=d.animation
                self.note=self.escape.note
                return out
            self.escape=None
        return super().process(d,i,pad)
