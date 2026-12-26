"""Shared frame controller for both the matrix and the live game."""
from moves import command
from roll import orient
from quake_timing import TIMES
from collections import deque

WINDOW={99:(115,130,0),108:(140,160,8),170:(100,165,4)}
ARMS=('cover','roll','farD','stump')
COLS=('low','pressure','jump','wait')
READY={0,1,2,21,22,23,*range(26,39)}
assert TIMES[15][3]==42

def eligible(p,age,first_gap,g,d,flag,stop):
    if p not in WINDOW or d not in READY or g<=70 or 0<stop<100 or (26<=d<=38 and flag&96==32):return False
    lo,hi,when=WINDOW[p]
    return age==when and lo<=first_gap<=hi

class Route:
    def __init__(self,arm,p,s,h,k):
        self.arm=arm
        self.phase=arm
        self.p=p
        self.h=h;self.k=k
        self.age=0
        self.grip=False
        self.damaged=False
        self.anchor=None
        self.charge=None
        self.ev=[]
        self.keys=deque({'cover':[], 'roll':[orient(385,s),0,0], 'farD':[512]*3,
                         'stump':command('stump','C',s,hold=2,press=4)}[arm])

    def step(self,d,p,s,h,k):
        # Input n sees the result of n-1. ACT 315 on the last frame defines offset one now.
        self.age+=1
        if not 0<min(h,k) or h<self.h or d>=250 or 70<=d<80:
            return None
        guard=orient(64 if self.p==108 else 96,s)
        if self.arm!='stump':
            if self.keys:return self.keys.popleft()
            if self.age>36 or (self.arm=='cover' and p!=self.p and self.age>8):return None
            return guard
        if self.charge is not None:
            if d==128 and k<self.k:
                self.ev.append('quake_hit')
                return None
            if self.age-self.charge>53 or (self.age-self.charge>14 and d!=128):return None
            return self.keys.popleft() if self.keys else 0
        if not self.grip:
            if d==142 and p==426:
                self.grip=True
                self.ev.append('grip')
                self.phase='gripped'
            elif self.age>39 or d in (141,155,194):
                self.ev.append('exit')
                return None
            else:return self.keys.popleft() if self.keys else orient(96,s)
        if not self.damaged and d==142 and k<self.k:
            self.damaged=True;self.k=k
            self.ev.append('landed')
            self.phase='sync'
        if self.damaged and self.anchor is None and p==315:
            self.anchor=self.age
            self.ev.append('anchor')
        if self.anchor is not None:
            if self.age-self.anchor+1==TIMES[15][3]:
                if d not in (0,1,2) or p not in (313,326):
                    self.ev.append('skip')
                    return None
                self.phase='quake';self.charge=self.age
                self.ev.append('quake')
                # Stump changes sides. Recompute forward at the first 623A input.
                self.keys=deque(command('quake','A',s))
                return self.keys.popleft()
            if p not in (315,327,313,326,301,302,303,304,305,306,307,308,309,310,311,312) and p<250:
                self.ev.append('early_escape')
                return None
        if self.age>166 or (self.damaged and self.anchor is None and (self.age>115 or p<250)):
            return None
        return 0
