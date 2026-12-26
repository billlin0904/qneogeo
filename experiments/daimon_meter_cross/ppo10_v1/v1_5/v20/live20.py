"""v2.0 ground controller. Only previously observed state is available."""
import random
from live19 import Live as Base
from clark_confirm import free,release
from roll import face,orient
from post_guard_confirm import BlockReply
from options20 import (READY,AIR,Response,ROWS,COLS,context,facts,observed,
                       tables,posture)
from policy20 import Band,adapt,mix,table

def unsafe_grab(d,p,g,y,flags,stop):
    # The next throw button is the commitment. Cancel only naked inputs.
    return (abs(y)>3 or p in AIR or 26<=p<=36 or 53<=p<=56 or
            g>86+2*(p==1) or (p==2 and g>64) or (p>=80 and p<250 and g>81 and p not in (88,99))
            or (flags&96)!=0 or stop not in (0,255) or d>=250)

class SafeReply(BlockReply):
    def observe(self,e):
        if not super().observe(e):return False
        _,_,p,g,y,_,_=e.hist[-1]
        # A crouch reset or a jump landing can conceal a second light.
        # Do not assume every still-active special is punishable either.
        recent=list(e.hist)[-28:]
        if (p in (1,21,22,23,45,46) or
            any(z[2] in AIR or z[2]==10 or 80<=z[2]<=97 or z[2]>=230 for z in recent)
            or (80<=p<200 and (p not in (166,168,169) or abs(y)>1))):
            self.age=None
            self.shield=12
            return False
        return True

class Live(Base):
    def __init__(self,net,seed,belief=None):
        super().__init__(net,seed,belief)
        self.install20(seed)

    def install20(self,seed):
        self.reply.__class__=SafeReply
        self.reply.shield=0
        if not hasattr(self,'pursuit'):self.pursuit=None
        self.rng20=random.Random(seed+20837)
        self.r20=self.pending20=None
        self.last20=-1;self.age20=0;self.did20=False
        self.no_grab20=0

    def learn20(self,p,ch,ex):
        if not self.pending20:return
        b,start,wait,elapsed=self.pending20
        if p>=250 or elapsed>105:
            b.see(None)
            self.pending20=None
            self.events.append('censor20')
            return
        col=None
        if p!=start or wait:
            wait+=1
            col=observed(p,ch,ex)
            if wait>=15 and col is None:col=3
        if col is None:
            self.pending20=(b,start,wait,elapsed+1)
        else:
            b.see(col)
            self.events.append(f'obs20:{COLS[col]}:{b.total}:{b.lam:.6f}')
            self.pending20=None

    def begin20(self,ch,ex,p,g,spec):
        lev,first,last,multi=facts(spec)
        ctx=context(spec,g)
        key,z=table(ch,ex,p,ctx,lev)
        if not hasattr(self.belief,'bands20'):self.belief.bands20={}
        # Share evidence across distances, but always use the current matrix.
        memory=self.belief.bands20
        prev=memory.get((ch,ex))
        b=Band(z)
        if prev:adapt(b,prev.c,prev.mass,prev.total)
        memory[ch,ex]=b
        pi,risk=mix(b,g,lev,first,last,multi)
        arm=self.rng20.choices(ROWS,weights=pi,k=1)[0]
        self.events.append(f'pick20:{p}:{key}:{arm}:{g}:{b.lam:.6f}:{risk:.7f}')
        self.pending20=(b,p,0,0)
        self.r20=Response(arm,ch,ex,p,spec)
        self.r20.t=self.age20-1
        self.did20=True
        self.reply.age=None
        self.reply.shield=0
        release(self)

    def pad(self,e,decide):
        if e.d.character!=2:return super().pad(e,decide)
        _,d,p,g,y,h,k=e.hist[-1]
        ch,ex=e.p.character,e.r[0x82d7]
        stop,flags=e.r[0x8425],e.r[0x83e2]
        s=face(e.p,e.d)
        ok=0<min(h,k) and max(h,k)<=103
        hurt=h<e.hist[-2][-2]
        self.no_grab20=max(0,self.no_grab20-1)
        if self.last20!=p:
            self.last20=p;self.age20=0;self.did20=False
        self.age20+=1
        self.learn20(p,ch,ex)
        if self.r20 and (not ok or (p!=self.r20.act and not self.r20.seq and not self.r20.sent)):
            self.r20=None
        spec=tables().get((ch,ex,p)) if 80<=p<250 else None
        if ok and not hurt and d in READY and abs(y)<=3 and not self.r20:
            committed=(self.bot.action=='tenchi' and self.bot.pending and
                       (e.hist[-1][0]&3 or (g<=85 and len(self.bot.pending)<=10)))
            if (spec and not committed and not self.did20 and self.age20<=15 and g<=144
                and free(self) and not getattr(self,'buf_r',None)
                and not getattr(getattr(self,'jump17',None),'active',None)
                and not getattr(getattr(self,'counters',None),'keys',None)):
                lev,first,last,multi=facts(spec)
                if multi or lev=='mid' or (98<=p<=115 and first>=11 and g<=105):
                    self.begin20(ch,ex,p,g,spec)
        if self.r20:
            r=self.r20
            x=r.step(d,p,g,s,hurt,stop,flags)
            if x is not None:
                if r.sent==r.t or r.throw==r.t:self.events.append('send20:'+r.label)
                self.action='v20_'+r.label
                return x
            self.r20=None
        if self.reply.shield:
            self.reply.shield-=1
            if hurt or not ok or d not in READY or g>75 or abs(y)>4:
                self.reply.shield=0
            elif free(self):
                release(self)
                self.action='v20_continue'
                return orient(posture(spec,1) if spec else 96,s)
        def choose():
            a=decide()
            if a==4 and (self.no_grab20 or p in AIR or abs(y)>5 or g>108 or (p==2 and g>82)):
                self.events.append('skip20:tenchi')
                return 0
            return a
        x=super().pad(e,choose)
        # Check the first frame of a guarded jab before it reaches FBNeo.
        if self.reply.shield==12 and not self.reply.active and free(self) and d in READY:
            release(self)
            self.events.append('delay20:2a')
            self.action='v20_continue'
            return orient(posture(spec,1) if spec else 96,s)
        if (self.action in ('tenchi','stock_throw') and x is not None and x&3
            and not (e.hist[-1][0]&3) and not self.bot.lock and p<250 and d in READY):
            just_rose=any(a[2]==72 for a in list(e.hist)[-9:])
            if just_rose or unsafe_grab(d,p,g,y,flags,stop):
                release(self)
                self.no_grab20=14
                self.events.append('stop20:'+self.action)
                self.action='v20_brake'
                return orient(64 if p in AIR else posture(spec,1) if spec else 96,s)
        return x
