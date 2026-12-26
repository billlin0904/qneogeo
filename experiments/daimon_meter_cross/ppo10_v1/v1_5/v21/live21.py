"""v2.1 — arbitration only. Reuse the frozen ground game, move timings and posterior."""
from live20 import Live as V20, Base, SafeReply, BlockReply, READY,AIR,face,orient,free,release,tables,facts,posture
from yamazaki_game import DEFENSE
from wave_guard import FLIGHT

MIN_GAP=87

def brake(g):
    # At first punch commitment the real distance supersedes stale approach data.
    return g>=MIN_GAP

def skip(g,cool,p,y):
    # No carry-over veto after an approach has put us back inside the threshold.
    return brake(g) and (cool or p in AIR or abs(y)>5 or g>108 or p==2)

# ACTs are per opponent, not global attack IDs. These ranges mirror the
# frozen character handlers. A claim delegates the whole tick to the old
# stack once, never running it speculatively or consuming an extra draw.
GUARDS={
    7:('robert',((999,(140,142,146,148,159,169,177,178,181)),(163,(97,107,108,112,115,116,123,128,129,132,133,135)),(100,(45,46)))),
    9:('leona',((248,(142,144)),(132,(115,108,90,131,135,116)))),
    11:('clark',((117,(7,8,17,18,117,123)),(105,(161,162,164)))),
    14:('chin',((999,(158,170,181,183,186)),(146,(81,88,97,98,103,115,128,130,131,138,139,140)),(65,(72,)))),
    15:('chizuru',((210,(97,99,101,108,115,129,130,138,139,140,141,142,143,169,177,179,181)),)),
    20:('choi',((260,(168,169,170,226)),(145,(115,116,138,139,142,160,161,162)))),
    34:('lucky',((160,(97,115)),(999,(128,130,134,136,146,147,148,149,199,201,202,203,204)),(151,(98,99,108,112,116)),(175,(117,123,124,237)))),
    36:('boss',((999,(159,172,174,115,88,90,97,98,99,108,112,116,117,120,121,122,123,124)),(148,(1,21,22,23)),(999,(51,52)))),
}
def signal(ch,ex,p,g,y):
    if not ex and p in FLIGHT.get(ch,()) and g<=260:return 'wave'
    if (ch,p) in DEFENSE and g<=DEFENSE[ch,p][1]:return 'act'
    if ch in GUARDS:
        name,groups=GUARDS[ch]
        for radius,acts in groups:
            if g<=radius and p in acts:return name
    if ch==11 and (p==187 and g>=90 or p==189 and 84<=g<=184):return 'clark'
    if ch==9 and p in (112,117,123) and y<0 and g<=110:return 'leona'
    return ''

def priority(l,e,ch,ex,p,g,y):
    if getattr(l,'wave',None) or getattr(l,'wave_brake',None) or getattr(l,'wave_jump',False):return 'wave'
    if getattr(l,'buf_r',None):return 'boss'
    if ch==7 and getattr(l,'ro_keys',None):return 'robert'
    if ch==34 and (getattr(l,'escape',None) or getattr(l,'lucky_keys',None)):return 'lucky'
    if ch==3 and e.d.animation in (30,31) and g<=43 and p in (0,1,2):return 'terry'
    if ch==9 and p==1 and g<=82 and g<e.hist[-4][3]:return 'leona'
    if ch==7 and p==1 and g<=77 and g<e.hist[-2][3]:return 'robert'
    if ch==11 and (getattr(getattr(l,'counters',None),'follow',None) or
                   getattr(getattr(l,'clark_jd',None),'tick',None) is not None):return 'clark'
    if ch in (9,20,24):
        mgr=getattr(l,{9:'leona',20:'choi',24:'yam'}[ch],None)
        if getattr(mgr,'ex',None) or getattr(mgr,'keys',None):return 'exchange'
    if getattr(l.anti_grab,'phase',''):return 'grapple'
    return signal(ch,ex,p,g,y)

class Reply(SafeReply):
    def observe(self,e):
        if self.owner:
            return BlockReply.observe(self,e)
        return super().observe(e)

class Live(V20):
    def install20(self,seed):
        super().install20(seed)
        self.priority_logged=-1
        self.reply.__class__=Reply
        self.reply.owner=''
    def pad(self,e,decide):
        if e.d.character!=2:return Base.pad(self,e,decide)
        _,d,p,g,y,h,k=e.hist[-1]
        ch,ex=e.p.character,e.r[0x82d7]
        stop,flags=e.r[0x8425],e.r[0x83e2]
        s=face(e.p,e.d)
        ok=0<min(h,k) and max(h,k)<=103
        hurt=h<e.hist[-2][-2]
        self.no_grab20=max(0,self.no_grab20-1)
        if self.last20!=p:
            self.priority_logged=-1;self.last20=p;self.age20=0;self.did20=False
        self.age20+=1
        self.learn20(p,ch,ex)
        if self.r20 and (not ok or (p!=self.r20.act and not self.r20.seq and not self.r20.sent)):
            self.r20=None
        spec=tables().get((ch,ex,p)) if 80<=p<250 else None
        owner=priority(self,e,ch,ex,p,g,y) if ok else ''
        self.reply.owner=owner
        if owner:
            # Keep a committed roll/motion intact. An uncommitted hold can yield.
            self.reply.shield=0
            if self.r20 and not self.r20.sent:
                self.r20=None
        if ok and not hurt and d in READY and abs(y)<=3 and not self.r20:
            committed=(self.bot.action=='tenchi' and self.bot.pending and
                       (e.hist[-1][0]&3 or (g<=85 and len(self.bot.pending)<=10)))
            if (spec and not committed and not self.did20 and self.age20<=15 and g<=144
                and free(self) and not getattr(self,'buf_r',None)
                and not getattr(getattr(self,'jump17',None),'active',None)
                and not getattr(getattr(self,'counters',None),'keys',None)):
                lev,first,last,multi=facts(spec)
                if multi or lev=='mid' or (98<=p<=115 and first>=11 and g<=105):
                    if owner:
                        if self.priority_logged!=p:
                            self.events.append(f'priority21:{owner}:{p}:{g}')
                            self.priority_logged=p
                    else:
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
            if a==4 and skip(g,self.no_grab20,p,y):
                self.events.append('skip20:tenchi')
                return 0
            return a
        x=Base.pad(self,e,choose)
        # Check the first frame of a guarded jab before it reaches FBNeo.
        if self.reply.shield==12 and not self.reply.active and free(self) and d in READY:
            release(self)
            self.events.append('delay20:2a')
            self.action='v20_continue'
            return orient(posture(spec,1) if spec else 96,s)
        if (self.action in ('tenchi','stock_throw') and x is not None and x&3
            and not (e.hist[-1][0]&3) and not self.bot.lock and p<250 and d in READY):
            if brake(g):
                release(self)
                self.no_grab20=14
                self.events.append('stop20:'+self.action)
                self.action='v20_brake'
                return orient(64 if p in AIR else posture(spec,1) if spec else 96,s)
        return x
