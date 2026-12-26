"""v1.8 live adapter. No enemy input, branch, previous outcome or future observation."""
from omega_live import Live as Live17
from clark_confirm import free
from roll import face,orient
from guard18 import contact
from policy18 import load,posture

class Guard:
    def __init__(self):
        self.act=None
        self.stop=255
        self.bank=load()[1]
    def advance(self,e):
        d,p=e.d.animation,e.p.animation
        stop=e.r[0x8425]
        key=(e.p.character,e.r[0x82d7],p)
        if self.act!=key:
            self.act=key
            self.stage=1
            self.age=0
            self.done=False
            self.cache={}
        else:
            self.age+=1
            if contact(self.stop,stop) and e.r[0x83e2]&96==32 and 26<=d<=38:
                self.stage+=1
                self.cache={}
                self.done=False
        self.stop=stop
    def adjust(self,live,e,x):
        if x not in (64,96,128,160,0,32):return x
        d=e.d.animation
        if not (d in (0,1,2,21,22,23,45,46,47) or 26<=d<=38):return x
        _,_,p,g,dy,h,k=e.hist[-1]
        if not (80<=p<250 and 0<min(h,k) and max(h,k)<=103):return x
        v=self.bank.get((*self.act,self.stage))
        if v is None or self.age>v['last']+1 or g>v['maxGap']+10:return x
        # Never turn a motion input, roll, throw or combo into an unrelated guard.
        # Defensive directional holds remain eligible while a guard timer is set.
        s=face(e.p,e.d)
        old=orient(x,s)
        name=live.action or ''
        defensive=('guard' in name or name in ('boss_low','boss_high','low','high','block','defend'))
        if old not in (64,96) and not (old in (0,32,128) and
                name in ('walk','idle','neutral','wait','stand','approach','dash') and v['level']!='upper'):
            return x
        if not defensive and not free(live):return x
        if getattr(live.bot,'pending',None) and not defensive:return x
        if getattr(getattr(live,'jump17',None),'active',None):return x
        if getattr(live,'buf_r',None) or live.super_keys or live.reply.active:return x
        low=int(bool(old&32))
        if low not in self.cache:
            self.cache[low]=posture(v,self.stage,dy,g,low)
        y=self.cache[low]
        # The original posture is already valid when both guards succeeded.
        # Reject an uncertain PPO proposal instead of inventing a new guard level.
        if v['level']=='upper' or (y and v['level']!='low') or (not y and v['level']!='mid'):
            return x
        new=96 if y else 64
        if old==new:return x
        if not self.done:
            live.events.append(f'guard18:{p}:{self.stage}:{self.age}:{v["level"]}:{old}:{new}')
            self.done=True
        live.action='guard18_low' if y else 'guard18_high'
        return orient(new,s)

class Live(Live17):
    def pad(self,e,decide):
        if e.d.character!=2:return super().pad(e,decide)
        if not hasattr(self,'defense18'):self.defense18=Guard()
        self.defense18.advance(e)
        return self.defense18.adjust(self,e,super().pad(e,decide))
