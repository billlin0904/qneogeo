"""Causal cross-up defense on top of the frozen v1.8 adapter."""
from collections import deque
from live18 import Live as Live18
from clark_confirm import free
from policy19 import decision
from cue19 import cue,new_key,AIR,FREE

def available(live,x):
    if x not in (64,96,128,160,0,32):return False
    name=live.action or ''
    defensive=('guard' in name or name in ('boss_low','boss_high','low','high','block','defend','cross19'))
    if not defensive:
        if name not in ('walk','idle','neutral','wait','stand','approach','dash'):return False
        if not free(live) or live.bot.pending:return False
    if getattr(getattr(live,'jump17',None),'active',None):return False
    return not (getattr(live,'buf_r',None) or live.super_keys or live.reply.active)

class Cross:
    def __init__(self):
        self.hist=deque(maxlen=48)
        self.act=None
        self.plan=None
    def adjust(self,live,e,old):
        p,d=e.p.animation,e.d.animation
        x=e.p.x-e.d.x
        y,h,k=e.hist[-1][4:7]
        self.hist.append((x,y,p,d))
        if self.act!=p or y>=-1:
            self.act=p
            self.plan=None
            self.used=False
        if p not in AIR or y>=-1:return old
        if (d not in FREE or e.r[0x8425] not in (0,255) or
                not (0<min(h,k) and max(h,k)<=103) or not available(live,old)):
            self.plan=None
            return old
        if not self.used:
            test=cue(self.hist)
            if test:
                sign,features=test
                self.used=True
                opt=decision(features)
                if opt:self.plan=(opt,0,sign,False)
        if self.plan is None:return old
        opt,dt,sign,marked=self.plan
        # Stop as soon as the opponent retreats or the original guard has caught up.
        if (dt>7 or x*sign < -12 or x*sign>28 or
                (x-self.hist[-2][0])*sign>1):
            self.plan=None
            return old
        key=new_key(opt,dt,sign,x,y,p,d,old)
        if key!=old:
            if not marked:
                live.events.append(f'cross19:{p}:{opt}:{dt}:{sign}:{x}:{y}:{old}:{key}')
                marked=True
            live.action='cross19'
        self.plan=opt,dt+1,sign,marked
        return key

class Live(Live18):
    def pad(self,e,decide):
        x=super().pad(e,decide)
        if e.d.character!=2:return x
        if not hasattr(self,'cross19'):self.cross19=Cross()
        return self.cross19.adjust(self,e,x)

