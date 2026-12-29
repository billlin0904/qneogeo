"""Corner-only arbitration on top of the frozen back-hop detector. No access to P1 inputs."""
from pathlib import Path
import json,random
from ground import GroundGuard
from corner_moves import guard, Action, wall, context, abort,COLS
ROOT=Path(__file__).resolve().parent
GAME=json.loads((ROOT/'policies.json').read_text())
assert GAME['columns']==COLS
def labels(key):return GAME['hop_actions' if key.startswith('hop_') else 'actions']
CUES=('evade','step_down')
def response(act):
    if act==209:return 'head'
    if act in (155,194,156,169,178):return 'throw'
    if act in (97,98):return 'low'
    if act==129:return 'feint'
    if act in (137,139):return 'cloud'
    return None

def mix(ctx,h):
    game=GAME['games'][ctx]
    M,p=game['M'],game['p']
    n=sum(h)
    q=[(x+.5)/(n+len(COLS)*.5) for x in h]
    br=max(range(len(p)),key=lambda j:sum(x*y for x,y in zip(M[j],q)))
    risk=max([0.0]+[sum(pi*row[k] for pi,row in zip(p,M))-M[br][k] for k in range(len(q))])
    raw=.45*n/(n+4)
    w=min(raw,1.5/risk) if risk>0 else raw
    pi=[v*(1-w)+w*(k==br) for k,v in enumerate(p)]
    return dict(prior_p=p,counts=h[:],q=q,br=labels(ctx)[br],risk=risk,raw=raw,weight=w,pi=pi)

class Corner(GroundGuard):
    def __init__(self,seed,emit=None):
        super().__init__()
        self.rng=random.Random(seed+980020)
        self.rows={k:[0.]*len(COLS) for k in GAME['games']}
        self.pending=None
        self.play=None
        self.frame=0
        self.emit=emit or (lambda x:None)
        self.last=None
        self.seen=0
        self.whiff=0
        self.probe=None
    def observe(self,d,i):
        if self.pending is None:return
        origin,key=self.pending
        age=self.frame-origin
        label=response(d.animation)
        if label is None:
            if d.animation>=250 or i.hp>=128 or d.hp>=128:label='censored'
            elif age>=18:
                label='bait' if d.animation in (0,1,2,21,22,23,26,27,28,29,30,31,34,35,36,37) else 'censored'
            else:return
        if label in COLS:
            h=self.rows[key]
            h[:]=[.85*v+int(idx==COLS.index(label)) for idx,v in enumerate(h)]
            self.seen+=1
        self.emit(dict(event='observe',frame=self.frame,origin=origin,ctx=key,act=d.animation,label=label,
                       counts=self.rows[key][:],seen=self.seen))
        self.pending=None
    def choose(self,key):
        pol=mix(key,self.rows[key])
        draw=self.rng.random()
        for j,v in enumerate(pol['pi']):
            draw-=v
            if draw<0:break
        return labels(key)[j],pol
    def process(self,d,i,pad):
        self.frame+=1
        if (d.character,i.character)!=(2,27) or d.hp>=128 or i.hp>=128:
            self.pending=self.play=self.probe=None
            self.reset()
            return pad
        self.observe(d,i)
        self.whiff=12 if d.animation==194 else max(0,self.whiff-1)
        out=super().process(d,i,pad)
        if self.note in CUES and wall(d,i):
            cue=self.note
            gap=abs(i.x-d.x)
            key=context(cue,gap)
            assert self.pending is None
            self.wait=self.recent=self.lock=0
            self.hop=None
            self.cooldown=32
            self.probe=(self.frame,guard(i,d)&192,cue,key,gap,bool(self.whiff))
        if self.probe:
            first,back,cue,key,gap,whiff=self.probe
            elapsed=self.frame-first
            if abort(i,elapsed):
                self.probe=None
                return out
            # Require a visible crouch transition, not just a predicted opponent move.
            hold=1 if cue=='evade' else 3 if whiff else 0
            if elapsed<hold:
                self.note='wall_watch' if not elapsed else 'wall_follow'
                # A second back tap during the post-whiff transition can produce a vulnerable backdash.
                return 0 if whiff and cue=='step_down' and elapsed==0 else guard(i,d)
            self.probe=None
            if d.animation==209:
                self.emit(dict(event='cover',frame=self.frame,origin=first,act=209,seen=self.seen))
                self.play=Action('guard',back)
            else:
                if d.animation==21 and not whiff:
                    key='hop_'+key
                name,policy=self.choose(key)
                self.last=dict(event='choose',frame=self.frame,origin=first,ctx=key,cue=cue,gap=gap,x=i.x,
                               act=d.animation,selected=name,seen=self.seen,**policy)
                self.emit(self.last)
                self.pending=(self.frame,key)
                self.play=Action(name,back)
        if self.play:
            move=self.play
            start=move.t==0
            was=move.converted
            y=None if self.note=='blocked_jd' else move.tick(d,i)
            if y is None:
                self.play=None
                return out
            self.note='wall_'+move.name if start else 'wall_follow'
            if not was and move.converted:
                self.note='wall_escape'
                self.emit(dict(event='late_hop',frame=self.frame,act=d.animation,seen=self.seen))
            return y
        return out
