"""v0.3 physical inputs shared by the paired emulator and the online option driver.
All plans use relative numpad directions. t=0 is the first pad, F1 in the reports.
"""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent),str(HERE.parent/'wake01'),str(HERE.parent/'v02')]
from lab import ROOT,word,signed,mask,flip,hp,bcd
import options as old
import routes as v02
import link
import oki

def plan(name,w=0):
    """gate[t] is the entire required sequence of damaging actions before button t."""
    if name.startswith('wake_'):
        key=name[5:]
        p,g=oki.inputs('low_seal' if key=='low' else key,w)
        g={t:tuple(x for x,_ in seq) for t,seq in g.items()}
        if key=='low':
            p[w+14:]=[0]*16
            g.pop(w+26)
        elif key=='hopD':
            g.update({w+15:(123,),w+25:(123,98)})
        elif key=='tick6C':
            # Walk-up throw only on a real blocked 2B. Never treat a whiff as a block.
            g[w+17]='block'
        elif key=='bait':
            return p[:w+35],g
        return p[:max(i for i,x in enumerate(p) if x)+1],g
    if name.startswith('nor_'):
        _,key,tap,end=name.split('_')
        p=[0]*51
        link.put(p,0,'63214'+key)
        link.put(p,int(tap)-1,key,3)
        if end!='stop':
            assert (key in 'AC')==(end in 'AC')
            link.put(p,21 if tap=='18' else 31,'214'+end)
        return p[:max(i for i,x in enumerate(p) if x)+1],{}
    if name.startswith('link_'):
        p,g,order=link.plan(name[5:])
        return p[:max(i for i,x in enumerate(p) if x)+1],{t:tuple(order[:n]) for t,n in g.items()}
    if name in v02.BOOK:
        keys,g,_=v02.BOOK[name]
        return [keys.get(t,0) for t in range(max(keys)+1)],g
    if name=='direct':
        return [32,32,34,34,34,32]+old.motion('2141236A'),{18:(106,)}
    if name=='high':return old.motion('6A'),{}
    if name=='throw':return old.motion('6C'),{}
    if name=='sweep':return [32]*2+[544]*6+[0]*45,{}
    if name=='jab':return [32]*2+[33]*3+[32]*5,{}
    raise KeyError(name)

def rows(zone,wall,bar):
    if zone=='wake':
        return ['wake_'+x for x in ['low','overhead','late6C','late6D','tick6C','hopD','bait']+
                (['low_seal','formationB_low'] if bar else [])]
    if zone=='close':
        return ['jab','high','throw','sweep','quick','low_dp','mid_clone','block_low']+(
          ['low_seal','seal','direct']+(['lights_seal','wall_seal'] if wall else []) if bar else [])+(['lights'] if wall else [])
    # Two different ways to vary the attack: delaying the second button, or adding Ten Zui.
    opts=['nor_A_18_stop','nor_A_22_stop','nor_A_18_C','nor_B_18_D',
          'nor_B_22_D','nor_C_18_C','nor_D_18_D','block_high','dash']
    if zone=='jump':
        opts+=['jc_low_half','jc_low_quick','jc_half','jc_quick']
        if bar:opts+=['link_2A_direct','jc_low_seal','jc_seal']+(
            ['link_2C_A','link_2C6A_A','link_5C_A','jc_formation_d'] if wall else [])
    return opts

ZONES=('close','jump','mid','far','wake')
NEW=sorted({x for z in ZONES for a in rows(z,1,1) for x in [a] if x not in old.BASIC and x not in old.BOOK})
def table_key(zone,wall,bar):
    return f'{zone}-{int(wall)}-{int(bar)}'

class Action:
    def __init__(self,m,name,w=0):
        self.name=name
        self.spare=name in old.BOOK or (name in old.BASIC and name!='sweep')
        if self.spare:self.impl=old.Option(m,name)
        else:self.pad,self.gates=plan(name,w)
        self.t=0
        self.right=m.face()
        self.mine=hp(m.r,m.me)
        self.prev=hp(m.r,m.them)
        self.hits=[]
        self.cancelled=self.blocked=False
        self.w=w
    def next(self,m):
        if self.spare:
            val=self.impl.next(m)
            self.t=self.impl.i
            self.cancelled=self.impl.cancelled
            return val
        t=self.t
        if t>=len(self.pad) or self.cancelled:return None
        a,b=m.me,m.them
        r=m.r
        v=hp(r,b)
        q=bcd(r[b+0x1b1])
        if v<self.prev:self.hits.append((word(r,a+114),q))
        if 26<=word(r,b+114)<=38 and not q and (0<r[a+0x125]<128 or 0<r[b+0x125]<128):
            self.blocked=True
        self.prev=v
        prefix=self.gates.get(t)
        bad=False
        if prefix=='block':bad=not self.blocked or bool(self.hits)
        elif prefix:bad=self.hits!=[(x,j+1) for j,x in enumerate(prefix)]
        if self.name=='sweep' and t>=13 and (self.blocked or (not self.hits and t>=24)):
            # Release on block or whiff; only the grounded hit can arm wake pressure.
            bad=True
        if self.name.startswith('wake_') and t<self.w and word(r,b+114)==69:bad=True
        if self.mine>hp(r,a) or self.right!=m.face() or bad:
            self.cancelled=True
            return None
        self.t+=1
        return self.pad[t] if self.right else flip(self.pad[t])

def orient(m,k):
    return k if m.face() else flip(k)
def guard(m):
    air=signed(m.r,m.them+38)<signed(m.r,m.me+38)-6
    return orient(m,64 if air else 96)
