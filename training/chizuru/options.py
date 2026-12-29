"""Relative physical inputs for Chizuru. Frame indices start at zero.
Only directions may be buffered before the hit confirm. A whiff or block aborts.
"""
from lab import ROOT, mask, flip, hp, word, bcd, signed
import csv

with (ROOT/'combos.csv').open(encoding='utf8') as f:
    ROUTES={r['id']:r for r in csv.DictReader(f)}

def motion(key):
    return [mask(v) for v in key[:-2] for _ in range(2)]+[mask(key[-2:])]*6

def compile_combo(name):
    spec=ROUTES[name]
    first=spec['starter']
    pad=[mask(first[0])]*2+[mask(first)]*2+[mask(first[0])]*16
    def add(t,key):
        values=motion(key) if isinstance(key,str) else key
        pad.extend([0]*max(0,t-len(pad)))
        pad[t:]=values
    gates={11:1}
    if name=='slide':
        # Probe only. Never enable without passing the exact slide link.
        pad=[160]*2+[416]*8+[32]*37
        add(47,'2C')
        add(58,'6A')
        add(77,'2141236A')
        gates={47:1,58:2,89:3}
    elif name=='quick':
        add(11,'236A')
    elif first=='2B':
        add(20,'2A')
        if name=='low_dp':
            add(29,'623A')
            gates[29]=2
        else:
            add(24,'2141236A')
            gates[36]=2
    else:
        add(11,'6A')
        if name=='seal':
            add(30,'2141236A')
            gates[42]=2
        elif name=='formation':
            add(30,'236236D')
            gates[40]=2
            for i,k,n in ((90,'9',2),(106,'C',3),(135,'D',3),(180,'9',2),(197,'C',3),(223,'CD',4)):
                add(i,[mask(k)]*n)
            gates.update({90:2,135:3,180:4,223:5})
        else:
            key='A' if spec['position']=='corner' else 'D'
            add(30,'63214'+key)
            gates[38]=2
            add(50,[mask(key)]*3)
            if name=='wall_clone':
                add(60,'214C')
                gates[60]=3
            elif name=='wall_seal':
                add(69,'2141236A')
                gates[69]=3
    return pad,gates

BOOK={name:compile_combo(name) for name in ROUTES}
START_ACT={'2C':106,'5D':107,'2B':97,'3B':218}
BASIC={
    'block_low':[96]*7,'block_high':[64]*7,'walk':[128]*9,'dash':[128]*2+[0]*2+[128]*10,
    'poke':[2]*6+[0]*10,'kick':[512]*6+[0]*10,'jump_c':[144]*3+[0]*10+[2]*4+[0]*13,
    'sweep':[32]*2+[544]*6+[32]*5,'dp':motion('623A')+[0]*7,'reflect':motion('236A')+[0]*7,
    'clone':[ *motion('63214A'),0,0,1,1,1]+[0]*12,
}

class Option:
    """Stop pressing buttons after failed hit checks and recompute guard direction."""
    def __init__(self,m,name):
        self.name=name
        self.pad,self.gates=BOOK[name] if name in BOOK else (BASIC[name],{})
        self.start_hp=hp(m.r,m.them)
        self.self_hp=hp(m.r,m.me)
        self.right=m.face()
        self.i=0
        self.cancelled=False

    def next(self,m):
        i=self.i
        if i>=len(self.pad):return None
        if self.gates and (hp(m.r,m.me)<self.self_hp or self.right!=m.face()):
            self.cancelled=True
            return None
        if i in self.gates:
            hits=self.gates[i]
            if (hp(m.r,m.them)>=self.start_hp or bcd(m.r[m.them+0x1b1])<hits
                or (hits==1 and word(m.r,m.me+114)!=START_ACT[ROUTES[self.name]['starter']])
                or (hits==2 and self.name!='slide' and i<50 and
                    word(m.r,m.me+114)!=(88 if self.name.startswith('low_') else 212))):
                self.cancelled=True
                return None
        self.i+=1
        right=m.face() if self.name.startswith('block') else self.right
        return self.pad[i] if right else flip(self.pad[i])
