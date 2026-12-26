"""Paired FBNeo forks. Change only the direction request, never the attack."""
from engine18 import *
import engine18
from cue19 import *
from guard18 import contact
from pathlib import Path
B19=Path(__file__).resolve().parent
BUTTONS={'A':1,'B':256,'C':2,'D':512}
def scripts(task):
    if task=='choi':
        for gap in (89,):
            for delay in (16,21,26):yield gap,'hop','D',17,delay
        return
    if task=='trainset':
        gaps=(44,52,60,68,76,84,92,100,108,116,124,132)
        hops=[('C',12),('D',13),('A',15),('B',16),('C',17),('D',18),('B',19),('D',20)]
        full=[('D',19),('B',22),('C',24),('D',26),('A',27)]
    elif task=='extra':
        gaps=(49,57,65,73,81,88,97,105,113,121,129,137)
        hops=[('A',12),('B',13),('D',15),('C',16),('D',17),('A',19)]
        full=[('B',18),('A',22),('D',24),('C',26)]
    else:
        gaps=(47,55,63,71,79,87,95,103,111,119,127,135)
        hops=[('B',12),('D',14),('A',16),('C',18),('D',19)]
        full=[('C',20),('D',23),('A',25),('B',27)]
    for g in gaps:
        for typ,cases in [('hop',hops),('jump',full)]:
            for b,at in cases:yield g,typ,b,at,0

def run(c,r,net,neutral):
    task=sys.argv[1];shard,n=map(int,sys.argv[2:4]);tmp=Path(engine18.tmp)
    training=task in ('trainset','extra')
    if not training:from policy19 import decision
    for ch,ex in ([(20,0)] if task=='choi' else roster[shard::n]):
        file=B19/'results'/f'{task}-{ch:02d}-{ex}.csv'
        if file.exists():continue
        with file.with_suffix('.part').open('w',newline='') as out:
            w=csv.writer(out)
            w.writerow('ch ex side lag desired actual jump key press delay tick act'.split()+FIELDS+'opt switch cross result frame cost'.split())
            for side in ((1,) if task=='choi' else (0,1)):
                db=0x8100+512*side;pb=0x8300-512*side
                def pair():return fighters(r)[::1-2*side]
                def drive(a,b):c.step(b,a) if side else c.step(a,b)
                lags={'choi':(126,),'trainset':(102,108,110,115),'extra':(119,120,122,123)}.get(task,(137,140,142,144))
                for lag in lags:
                    setup(c,r,side,lag,ch,ex)
                    r[pb+0x171]=1-side
                    for _ in range(72):drive(0,0)
                    d,p=pair()
                    if d.hp==p.hp==103 and d.animation<25 and (p.animation<25 or p.animation==79):break
                else:raise RuntimeError((ch,ex,side))
                base=tmp/'start.state';c.save(base)
                ready=tmp/'ready.state';episode=tmp/'episode.state';desired0=-1
                for desired,route,button,at,delay in scripts(task):
                    if desired!=desired0:
                        c.load(base)
                        for j in range(90):
                            d,p=pair();g=abs(d.x-p.x)
                            if abs(g-desired)<3:break
                            drive(orient(128 if g>desired else 64,face(p,d)),0)
                        for _ in range(18):drive(0,0)
                        d,p=pair();g0=abs(d.x-p.x);s0=face(p,d);c.save(ready)
                        desired0=desired
                    c.load(ready)
                    length=2 if route=='hop' else 8
                    seq=[144]*length+[0]*(at-length)+[BUTTONS[button]]*5
                    if delay:seq+=[32]*delay+[288]*9
                    seq=[orient(k,-s0) for k in seq]+[0]*30
                    meta=[ch,ex,side,lag,desired,g0,route,button,at,delay]
                    start=None;hist=[];features=['']*len(FIELDS);first_act=0;options=[0]
                    # A neutral guard request, identical to the v1.8 cross-up
                    # reproduction. A pose or counter started elsewhere is not modeled here.
                    for opt in options:
                        if opt:c.load(episode)
                        flipped=changed=impact=0;outcome='none'
                        for j in range(start if opt else 0,len(seq)):
                            d,p=pair();x=p.x-d.x
                            y=int.from_bytes(r[pb+38:pb+40],'little',signed=True)-int.from_bytes(r[db+38:db+40],'little',signed=True)
                            act=p.animation
                            if x*s0<0 and not flipped:flipped=j+1
                            old=orient(64,face(p,d)) if act>=80 or 26<=d.animation<=38 else 0
                            if start is None:
                                hist.append((x,y,act,d.animation))
                                test=cue(hist)
                                if test and old and r[db+0x125] in (255,0):
                                    s,features=test;start=j;first_act=act;c.save(episode)
                                    if training:options.extend(range(1,len(NAMES)))
                                    else:options.append(decision(features) or -1)
                            a=old
                            if opt>0 and act==first_act:
                                a=new_key(opt,j-start,s,x,y,act,d.animation,old)
                                if a!=old and not changed:changed=j+1
                            stop=r[db+0x125];drive(a,seq[j])
                            if contact(stop,r[db+0x125]):
                                flags=r[db+0xe2]&96;after=pair()[0]
                                outcome='block' if flags==32 and 26<=after.animation<=38 else 'hurt' if flags==96 else 'other'
                                impact=j+1;break
                            if j>at+6 and y>=0 and act<80:break
                        cost=104-read_life(r)[1-side]
                        w.writerow(meta+[start+1 if start is not None else 0,first_act,*features,opt,changed,flipped,outcome,impact,cost])
                print('measured',ch,ex,side,flush=True)
        file.with_suffix('.part').replace(file)
if __name__=='__main__':launch(run)
