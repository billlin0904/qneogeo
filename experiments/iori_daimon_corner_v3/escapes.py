"""Causal inputs shared by FBNeo fitting, held-out drills and the live player."""
from guard import READY, BLOCK
from corner_moves import guard, wall, Action
from iori_confirmed_rekka import CloseCRekka

COLS=('heavy','jab','throw','wait','jump')
AB=257

def context(d,i,stock,pad):
    # FBNeo life is HP-1. A raw 0 is still one playable HP.
    if (d.character,i.character)!=(2,27) or not wall(d,i) or not (0<=i.hp<=103 and 0<=d.hp<=103):
        return None
    gap=abs(i.x-d.x)
    if (d.animation==123 and i.hitstop==10 and i.routine in BLOCK and
          i.contact_flags&96==32 and gap<=82):
        z='jd_near' if gap<=50 else 'jd_far'
    elif (d.animation==81 and 88<=gap<=120 and abs(i.y-d.y)<=3 and i.routine in READY
          and max(d.hitstop,i.hitstop)<=0 and pad in (guard(i,d),guard(i,d)&192)):
        z='neutral'
    else:
        return None
    return z+'_'+str(int(1<=stock<=5))

def options(ctx):
    if ctx.startswith('neutral'):
        return ['hold','jumpC','rollC']
    return ['hold','jumpC']+(['gc10','gc11'] if ctx.endswith('_1') else [])

def defense(d,i):
    return guard(i,d)&192 if d.y<i.y-4 else guard(i,d)

def classify(d):
    a=d.animation
    if a in (80,81,88,97):return 'jab'
    if 3<=a<=19 and a!=10:return 'jump'
    if a in (155,194,156,169,178):return 'throw'
    if 80<=a<=118 or a==209:return 'heavy'
    if a>=250:return 'censored'
    return None

class Observation:
    """Do not count the triggering jump or jab as the opponent's next choice."""
    def __init__(self,ctx):
        self.starter=123 if ctx.startswith('jd') else 81
        self.landed=False
        self.t=0
    def step(self,d):
        self.t+=1
        if d.animation>=250:return 'censored'
        if self.starter==123 and not self.landed and (d.animation==123 or 3<=d.animation<=19):
            return 'censored' if self.t>58 else None
        if self.starter==81 and not self.landed and d.animation==81:
            return 'censored' if self.t>58 else None
        self.landed=True
        result=classify(d)
        if result:return result
        if self.t>=55:return 'wait' if d.animation<=37 else 'censored'
        return None

class Escape:
    def __init__(self,ctx,name,d,i):
        assert name in options(ctx)
        self.name=name
        self.jd=ctx.startswith('jd_')
        self.start={'rollC':1,'gc10':10,'gc11':11}.get(name,0)
        self.fwd=(guard(i,d)&192)^192
        self.t=self.roll=self.press=self.jump=0
        self.prev=None
        self.follow=CloseCRekka()
        self.hp=i.hp
        self.motion=None
        self.note=''

    def tick(self,d,i,stock,combo):
        self.t+=1
        t=self.t
        self.note=''
        if (d.character,i.character)!=(2,27) or i.hp<self.hp or i.hp>103 or d.hp>103:
            return None
        if not self.start:
            if not self.jump and i.routine in READY and max(i.hitstop,d.hitstop)<=0:
                self.jump=t
                self.motion=Action('smartC',guard(i,d)&192)
            if not self.jump:
                if t>36:return None
                self.note='ab_wait'
                return defense(d,i)
            if self.name=='hold':
                if t-self.jump>=14:return None
                self.note='ab_hold'
                return defense(d,i)
            self.note='ab_jumpC'
            return self.motion.tick(d,i)
        if t<self.start:
            self.note='ab_wait'
            return defense(d,i)
        if t==self.start and self.jd and (not 1<=stock<=5 or i.routine not in BLOCK or
             i.contact_flags&96!=32 or not 0<=i.hitstop<=1):
            return None
        if not self.roll and i.animation in ((57,) if self.jd else (51,)):
            self.roll=t-1
        if t<self.start+4:
            self.note='ab_cancel' if self.jd else 'ab_forward'
            return self.fwd|AB
        if not self.roll:return None
        if self.press:
            route=self.follow
            route.observe(t-1,self.press,'standC',self.prev,(i,d),{0x84b1:combo})
            if (route.aborted or len(route.hits)==5 or
                (d.routine in BLOCK and d.contact_flags&96==32)):
                return None
            self.prev=i,d
            if not route.hits:
                if t-self.press>13 or i.animation not in (53,59,98):return None
                self.note='ab_confirm'
                return 0
            key=route.pad(t,i,d,False)
            if key is None:
                if route.aborted or len(route.hits)!=4:return None
                key=0
            self.note='ab_6A' if key in (65,129) else 'ab_rekka'
            return key
        age=t-self.roll
        edge=31 if self.jd else 29
        if age<edge:
            self.note='ab_travel'
            return 0
        if (age!=edge or i.animation!=(59 if self.jd else 53) or
            (i.x<d.x)!=(self.fwd==64) or abs(i.x-d.x)>47 or abs(i.y-d.y)>3 or
            max(d.hitstop,i.hitstop)>0 or d.animation>=250 or 3<=d.animation<=19 or
            80<=d.animation<=128):
            return None
        self.press=t
        self.prev=i,d
        self.note='ab_closeC'
        return 2
