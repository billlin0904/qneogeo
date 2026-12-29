"""Simultaneous range decisions. Observations come from resolved states only."""
import json,random
from pathlib import Path
from actions import D,I,Move,facing,band,ready

ROOT=Path(__file__).resolve().parent
TABLES=json.loads((ROOT/'equilibria.json').read_text())
BUDGET=1.5 # same units as the existing corner solver, here incl. approach shaping

def adapt(game,side,counts):
    if side=='d':
        m,prior=game['M'],game['p']
    else:
        prior=game['q']
        m=[[-x for x in row] for row in zip(*game['M'])]
    labels=game['i' if side=='d' else 'd']
    observed=[counts[k] for k in labels]
    n=sum(observed)
    q=[(x+.5)/(n+.5*len(labels)) for x in observed]
    values=[sum(a*b for a,b in zip(row,q)) for row in m]
    br=max(range(len(values)),key=values.__getitem__)
    risk=max([0.]+[sum(w*row[j] for w,row in zip(prior,m))-m[br][j] for j in range(len(q))])
    w=min(.45*n/(n+4),BUDGET/max(risk,1e-10))
    pi=[(1-w)*x+w*(j==br) for j,x in enumerate(prior)]
    assert risk*w<=BUDGET+1e-7 and abs(sum(pi)-1)<1e-7
    return dict(counts=counts.copy(),labels=labels,posterior=q,prior=prior,weight=w,
                risk=risk,br=game[side][br],pi=pi,changed=max(abs(a-b) for a,b in zip(pi,prior))>1e-8)

def mode(d,i,seconds,stale):
    if seconds<=10 or stale>=55:
        if d.hp<i.hp:return 'hurryD'
        if d.hp>i.hp:return 'hurryI'
    return 'base'

def outcome(side,p,a,advance):
    if side=='d':
        if p in (153,154):return 'waveC'
        if p in (98,99):return 'checkC'
        if p==97:return 'stepB'
        if p==122:return 'hopC'
    else:
        if p in (107,108):return 'stepD'
        if p in (51,52,53):return 'roll'
        if p in (45,46,47):return 'dash'
        if p==123:return 'hopD'
    if p>=250:return 'censored'
    if a>=36:
        if advance>=12 and p in (0,1,2,21,22,23):return 'stepB' if side=='d' else 'stepD'
        if ready_act(p) and advance<12:return 'cover'
        return 'censored'
    return None

def ready_act(p):return p in (0,1,2,21,22,23,26,27,29,30,31,35,36,37)

class Space:
    def __init__(self,side,seed,emit):
        self.side=side
        self.rng=random.Random(seed+512693)
        self.emit=emit
        self.h={k:0. for k in (I if side=='d' else D)}
        self.pending=self.move=self.anchor=None
        self.quiet=self.t=self.cool=self.seen=0
        self.tag=''
    def watch(self,d,i):
        self.t+=1
        self.tag=''
        p,q=(d,i) if self.side=='d' else (i,d)
        if self.pending:
            t,ctx,origin,direction=self.pending
            label=outcome(self.side,q.animation,self.t-t,(q.x-origin)*direction)
            if label:
                if label!='censored':
                    self.h={k:.85*x+int(k==label) for k,x in self.h.items()}
                    self.seen+=1
                self.emit(dict(event='observe',side=self.side,frame=self.t,origin=t,ctx=ctx,act=q.animation,
                               label=label,counts=self.h.copy(),seen=self.seen))
                self.pending=None
        g=abs(d.x-i.x)
        if (d.character!=2 or i.character!=27 or max(d.hp,i.hp)>103 or g<96 or abs(d.y-i.y)>3
                or max(d.hitstop,i.hitstop)>0 or not ready(d) or not (ready(i) or i.animation==99)):
            self.quiet=0
            self.anchor=None
        elif self.anchor is None or abs(d.x-self.anchor[0])+abs(i.x-self.anchor[1])>11:
            self.quiet=1
            self.anchor=d.x,i.x
        else:self.quiet+=1
    def use(self,d,i,seconds,allowed=True):
        p,q=(d,i) if self.side=='d' else (i,d)
        if self.move is None:
            if not allowed or self.t<self.cool or not self.quiet or not ready(p) or not ready(q):return None
            losing=p.hp<q.hp
            threshold=7 if seconds<=10 and losing else 13 if losing else 18
            if self.quiet<threshold or self.pending:return None
            g=abs(p.x-q.x)
            ctx=f'{band(g)}-{mode(d,i,seconds,self.quiet)}'
            game=TABLES[ctx]
            data=adapt(game,self.side,self.h)
            name=self.rng.choices(game[self.side],weights=data['pi'])[0]
            self.move=Move(name,p,q)
            self.pending=self.t,ctx,q.x,1 if q.x<p.x else -1
            self.cool=self.t+42
            self.emit(dict(event='choose',side=self.side,frame=self.t,ctx=ctx,selected=name,gap=g,seconds=seconds,
                           hp=[d.hp,i.hp],stale=self.quiet,seen=self.seen,**data))
        key=self.move.pad(p,q)
        if key is not None:self.tag='gap_'+self.move.name
        else:self.move=None
        return key

def clock(bcd):return 10*(bcd>>4)+(bcd&15)

def far_tech(choice,i,d):
    return (choice==2 and (i.character,d.character)==(27,2) and abs(i.x-d.x)>=96 and
            max(i.hp,d.hp)<=103 and i.animation<250 and d.animation not in (155,156,169,178,194))
