"""Shared option inputs for fitting and live play. Only current, pre-input observations."""
D=['cover','stepD','hopD','roll','dash']
I=['cover','checkC','waveC','hopC','stepB']
MOBILE={0x13ac8,0x14258,0x142ec,0x14394,0x14446,0x14966,0x14a3c,0x14bac,0x14c6c,0x14d26,0x14af2}
def ready(p):
    return (p.routine in MOBILE and p.hitstop<=0 and p.contact_flags&96!=32
            and p.animation in (0,1,2,21,22,23,26,27,29,30,31,35,36,37))
def band(g):return int(g>=120)+int(g>150)
def facing(p,q):return 128 if p.x<q.x else 64
class Move:
    def __init__(self,name,p,q):
        self.name=name
        self.f=facing(p,q)
        self.age=-1
        self.press=None
        self.life=p.hp
        self.air=False
    def pad(self,p,q):
        self.age+=1
        t,n,f=self.age,self.name,self.f
        g=abs(p.x-q.x)
        if p.hp!=self.life or max(p.hp,q.hp)>103 or p.animation>=250 or p.hitstop>0 or p.routine in (0x1d130,0x1d154):
            return None
        # Let crouching guards stand up before a dash/roll, and flush prior directions.
        if n in ('roll','dash','waveC','checkC','stepD','stepB'):
            t-=5
            if t<0:return 0
        if n in ('stepB','stepD') and self.press is not None:
            return (32 if n=='stepB' else 0) if t-self.press<6 else None
        if n in ('hopD','hopC'):
            if t<3:return f|16
            if 3<=p.animation<=19 or p.animation in (122,123):self.air=True
            elif self.air or t>=7:return None
            if t>=21:return None
            if 10<=t<=13:return 512 if n=='hopD' else 2
            return 0
        if n=='waveC':
            seq=(32,32,32|f,32|f,f|2,f|2,0)
            return seq[t] if t<len(seq) else None
        if n=='roll':return 257 if t<2 else 0 if t<5 else None
        if n=='checkC':return 2 if t<2 else 0 if t<7 else None
        if n=='cover':
            if t>=18:return None
            return (facing(p,q)^192)|(0 if 3<=q.animation<=19 or q.animation in (122,123) else 32)
        if facing(p,q)!=f or not (ready(p) or p.animation in (45,46,47)):return None
        if q.animation in (153,154,122,123) or 3<=q.animation<=19:return None
        if n=='dash':
            if g<=82 or t>=21:return None
            return 0 if t==2 else f
        if n in ('stepD','stepB'):
            if self.press is None and g>(99 if n=='stepD' else 59):
                if t>=39 or (q.animation in (98,99) and g<114):return None
                return f
            if self.press is None:self.press=t
            if t-self.press<=1:return 512 if n=='stepD' else 288
            return None
        raise ValueError(n)
def standby(p,q):
    return (facing(p,q)^192)|(0 if 3<=q.animation<=19 or q.animation in (122,123) else 32)
