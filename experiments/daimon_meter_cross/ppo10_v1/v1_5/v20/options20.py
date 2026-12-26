"""The same time-indexed, facing-relative defense runs in FBNeo and online."""
import json
from pathlib import Path
from functools import lru_cache
from roll import command,orient

ROOT=Path(__file__).resolve().parent
ROWS=('cover','ab','heavy','ab_throw')
COLS=('low','pressure','jump','wait')
READY={0,1,2,21,22,23,24,*range(26,39),45,46,47}
AIR={3,4,7,8,11,12,15,16,17,18,116,117,120,121,122,123,124}

@lru_cache(None)
def tables():
    bank=json.loads((ROOT.parent/'v18/defense18.json').read_bytes())
    forms={}
    for key,v in bank.items():
        ch,ex,act,stage=map(int,key.split(','))
        forms.setdefault((ch,ex,act),{})[stage]=v
    return forms

def facts(spec):
    lev=[v['level'] for k,v in sorted(spec.items())]
    delay=spec.get(1,{}).get('first',12)
    last=max(v['last'] for v in spec.values())
    level='mid' if 'mid' in lev else 'low' if 'low' in lev else 'upper'
    multi=max(spec)>1
    return level,delay,last,multi

def context(spec,g):
    lev,first,last,multi=facts(spec)
    return ('slow' if first>=11 else 'fast')+('near' if g<=82 else 'far')
def posture(spec,stage):
    # Anticipate a later mid/low even when the first active window whiffs.
    for k in sorted(spec):
        if k>=stage and spec[k]['level']!='upper':
            return 64 if spec[k]['level']=='mid' else 96
    return 64 if any(v['level']=='mid' for v in spec.values()) else 96

def observed(act,ch,ex):
    if act in AIR:return 2
    spec=tables().get((ch,ex,act))
    if spec and facts(spec)[0]=='low':return 0
    if 80<=act<250:return 1
    return None

class Response:
    def __init__(self,arm,ch,ex,act,spec):
        self.arm,self.ch,self.ex,self.act,self.spec=arm,ch,ex,act,spec
        self.t=self.sent=self.rolled=self.ukemi=self.throw=0
        self.seq=[];self.stage=1;self.prior=act;self.stop=255
        self.label='cover'
    def step(self,d,p,g,s,hurt,stop,flags):
        self.t+=1
        k=self.t
        if hurt or d>=250 or 70<=d<=79:return None
        if p!=self.prior:self.stage=1
        elif 0<stop<128 and (self.stop>=128 or stop>self.stop) and flags&96==32 and 26<=d<=38:
            self.stage+=1
        self.stop=stop;self.prior=p
        if self.sent and d==51:self.rolled=1
        if self.sent and d==135:self.ukemi=1
        if self.throw:
            if d==155 or d==194:return None
            if not self.seq:return None
        if self.seq:return self.seq.pop(0)
        if self.sent and (51<=d<=53 or 133<=d<=136):
            self.label='evade'
            return 0
        if p!=self.act or k>min(95,max(46,facts(self.spec)[2]+19)):return None
        if (self.arm=='ab_throw' and self.rolled and 27<=k-self.sent<=43 and
            d in (0,1,2,24,29,35) and g<=66 and flags&96==0 and stop in (0,255)):
            self.seq=list(command('tenchi','C',s))
            self.throw=k;self.label='punish'
            return self.seq.pop(0)
        if (not self.sent and self.arm!='cover' and (self.arm=='heavy' or k>8)
            and k<=21 and d in READY and stop in (0,255) and flags&96==0):
            self.sent=k
            if self.arm=='heavy':
                self.seq=list(command('ukemi','D',s));self.label='214D'
                return self.seq.pop(0)
            self.seq=[0,0];self.label='6AB'
            return orient(385,s)
        self.label='cover'
        return orient(posture(self.spec,self.stage),s)
