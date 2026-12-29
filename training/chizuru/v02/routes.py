"""Independent v0.2 combo probes. Directions can buffer, attack buttons need a hit."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from lab import ROOT, word, hp, bcd, mask, flip
from options import motion

# Opening, cancel, air entry. # is a three-normal control.
ROUTES={
 'lights':('2B','#',False),
 'lights_236':('2B','236A',False),
 'lights_dp':('2B','623A',False),
 'lights_seal':('2B','2141236A',False),
 'close_seal':('5C','2141236A',False),
 'jc_quick':('5C','236A',True),
 'jc_low_quick':('2C','236A',True),
 'jc_214':('5C','214D',True),
 'jc_low_214':('2C','214D',True),
 'jc_half':('5C','63214D',True),
 'jc_low_half':('2C','63214D',True),
 'jc_seal':('5C','2141236A',True),
 'jc_low_seal':('2C','2141236A',True),
 'jc_formation_b':('5C','236236B',True),
 'jc_formation_d':('5C','236236D',True),
}
FINAL={'623A':128,'236A':169,'214D':141,'63214D':141,'2141236A':176,
       '236236B':186,'236236D':187}
GROUND={'5C':98,'2C':106}
def recipe(name):
    normal,key,jump=ROUTES[name]
    inputs={}
    gates={}
    def put(i,k,n):
        inputs.update({j:mask(k) for j in range(i,i+n)})
    if normal=='2B':
        put(0,'2',47)
        put(2,'2B',2)
        put(20,'2A',3)
        put(39,'2A',6)
        gates[20]=(97,)
        gates[39]=(97,88)
        prefix=(97,88,88)
        when=43 if key=='2141236A' else 48
        if key=='#':return inputs,gates,prefix
    else:
        if jump:
            put(0,'9',2)
            put(18,'C',3)
            gates[40]=(122,)
            put(38,normal[0],10)
            put(40,normal,4)
            prefix=(122,GROUND[normal])
            when=46 if key.startswith('632') else 44 if len(key)>5 else 50
        else:
            put(2,'C',3)
            prefix=(98,)
            when=6
    seq=motion(key)
    inputs.update({when+j:k for j,k in enumerate(seq)})
    gates[when+len(seq)-6]=prefix
    if key.startswith('632'):put(62,key[-1],3)
    return inputs,gates,prefix

BOOK={name:recipe(name) for name in ROUTES}
class Confirm:
    """Validate the entire prefix via HP + new consecutive RUSH counts and ACTs."""
    def __init__(self,m,name):
        self.right=m.face()
        self.t=0
        self.name=name
        self.inputs,self.gates,self.prefix=BOOK[name]
        self.hp=hp(m.r,m.me)
        self.last=hp(m.r,m.them)
        self.seen=[]
        self.stop=0
    def send(self,m):
        t=self.t
        self.t+=1
        hp_now=hp(m.r,m.them)
        if hp_now<self.last:
            self.seen.append((word(m.r,m.me+114),bcd(m.r[m.them+0x1b1])))
        self.last=hp_now
        if self.stop or t>max(self.inputs):return 0
        if (m.face()!=self.right or hp(m.r,m.me)<self.hp or
            (t in self.gates and self.seen!=[(x,j+1) for j,x in enumerate(self.gates[t])])):
            self.stop=t+1
            return 0
        pad=self.inputs.get(t,0)
        return pad if self.right else flip(pad)
