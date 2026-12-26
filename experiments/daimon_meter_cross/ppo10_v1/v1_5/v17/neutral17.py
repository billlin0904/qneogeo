"""Cross-character jump decisions; no CPU pad, future action or privileged read."""
import random
from base12 import Band
from clark_confirm import free,release
from link17 import Link,form,COLS
from policy17 import table,blend
from roll import face

def observe(p,age):
    if p>=250:return 'censored'
    if p in (51,52,53,54,55,56):return 'roll'
    if p in (3,4,7,8,11,12,15,16,17,18) or 116<=p<=124:return 'hop'
    if p in (80,81,88,89):return 'jab'
    if p in (1,45,46,47):return 'walk'
    if p in (2,29,30,31):return 'retreat'
    if p in (21,22,23,35,36,37):return 'crouch'
    if p>=80:return 'censored'
    if age>=20:return 'idle' if p==0 else 'censored'

class JumpGame:
    def __init__(self,live):
        self.rng=random.Random(live.clark_seed+17903)
        if not hasattr(live.belief,'bands17'):live.belief.bands17={}
        self.bands=live.belief.bands17
        self.clock=self.cool=0;self.pending=self.active=None
    def advance(self,live,e):
        self.clock+=1
        _,d,p,g,y,h,k=e.hist[-1]
        if self.pending:
            b,start=self.pending
            label=observe(p,self.clock-start)
            if label:
                b.see(COLS.index(label) if label in COLS else None)
                live.events.append(f'obs17:{label}:{b.total}:{b.lam:.7f}')
                self.pending=None
        if self.active:return self.execute(live,e)

    def open(self,live,e):
        if self.clock<self.cool:return
        _,d,p,g,y,h,k=e.hist[-1]
        if not (60<=g<=104 and abs(y)<=3 and d in (0,1,2,21,22,23) and p in (0,1,21,22,23,45,46,47)
                and 0<min(h,k)<=max(h,k)<=103 and h==e.hist[-2][-2]):return
        if (live.bot.pending or live.wake or live.watch or live.pursuit or live.tracking or not free(live)
                or getattr(live,'wave',None) or getattr(live,'wave_brake',None)
                or getattr(getattr(live,'clark_jd',None),'tick',None) is not None
                or getattr(live,'buf_r',None) or getattr(live,'jab_recovery',0)
                or getattr(getattr(live,'counters',None),'keys',None)):return
        key=form(e.p.character,e.r[0x82d7])
        bank=table().get(key)
        if not bank:return
        st=int(1<=e.r[0x84e2]<=5)
        spec=bank[str(st)]
        # Use only the measured shared spacing envelope, including incoming steps.
        if not min(spec['gaps'])<=g<=max(spec['gaps']):return
        if (key,st) not in self.bands:self.bands[key,st]=Band(spec)
        b=self.bands[key,st]
        row,nash,bayes,risk,pi=blend(spec,st,b,self.rng.random())
        live.events.append(f'pick17:{row}:{nash}:{bayes}:{risk:.7f}:{b.lam:.7f}:{st}:{g}')
        self.pending=b,self.clock
        self.cool=self.clock+90
        dt,at=spec[row if row in ('early','late') else 'late']
        release(live)
        self.active=Link(row,face(e.p,e.d),dt,at,spec['reach'])
        return self.execute(live,e)

    def execute(self,live,e):
        _,d,p,g,y,h,k=e.hist[-1]
        old=e.hist[-2]
        seq=self.active
        key=seq.step(d,p,g,y,h<old[-2] or min(h,k)<=0 or max(h,k)>103,
                     k<old[-1],e.r[0x84e2],face(e.p,e.d))
        label='v17_'+seq.label
        if label!=live.action:live.events.append(label)
        live.action=label
        if seq.done:self.active=None
        return key

