"""Fresh symmetric FBNeo forks, no game record from the ten demo openings."""
import engine18 as eng
from timing import *
import csv,hashlib
from pathlib import Path

B=Path(__file__).resolve().parent
def reaction(n,j,s):
    if j=='low':return 32|(256 if n%6<2 else 0)
    if j=='pressure':return orient(128,s)|(256 if n%9<3 else 0)
    if j=='jump':return orient(144,s) if n%31<3 else 512 if 12<=n%31<16 else 0
    return orient(96,s)
def opening(act,s):
    pad={99:[0,2,2,2],108:[0,512,512,512],170:[32,32,160,160,128,130,130,130]}[act]
    return [orient(x,s) for x in pad]+[0]*18
def run(c,r,net,neutral):
    tmp=Path(eng.tmp);out=[];seen=set()
    for lag in (110,122):
        for side in (0,1):
            sign=1-2*side;db=0x8100+512*side;pb=0x8300-512*side
            def step(a,b):
                c.step(b,a) if side else c.step(a,b)
            def state():
                d,p=eng.fighters(r)[::sign]
                return d.animation,p.animation,1 if d.x<p.x else -1,abs(d.x-p.x),*eng.read_life(r)[::-sign]
            eng.setup(c,r,side,lag,15,0)
            r[pb+0x171]=1-side
            for _ in range(70):step(0,0)
            assert state()[-2:]==(104,104),state()
            anchor=tmp/'origin.state';fork=tmp/'cue.state';c.save(anchor)
            for act,targets in [(99,[117,121,125,129]),(108,[142,147,153,158]),(170,[119,136,155,175])]:
                for target in targets:
                    c.load(anchor)
                    for _ in range(100):
                        d,p,s,g,h,k=state()
                        if abs(g-target)<=1:break
                        step(orient(128 if g>target else 64,s),0)
                    for _ in range(20):step(0,0)
                    d,p,s,g,h,k=state()
                    for b in opening(act,-s):
                        step(0,b)
                        if state()[1]==act:break
                    d,p,s,first,h,k=state()
                    assert p==act,(act,state())
                    dt=WINDOW[act][2]
                    for _ in range(dt):
                        step(orient(64 if act==108 else 96,s),0)
                    d,p,s,g,h,k=state()
                    if p!=act or not eligible(act,dt,first,g,d,r[db+0xe2],r[db+0x125]):
                        print('outside',lag,side,act,first,g,d,p,flush=True);continue
                    c.save(fork);sha=hashlib.sha256(bytes(r)).hexdigest()
                    assert sha not in seen;seen.add(sha)
                    for arm in ARMS:
                        for j in COLS:
                            c.load(fork)
                            assert sha==hashlib.sha256(bytes(r)).hexdigest()
                            opt=Route(arm,act,s,h,k);active=True
                            for tick in range(1,181):
                                dd,pp,ss,gg,a,b=state()
                                x=opt.step(dd,pp,ss,a,b) if active else None
                                if x is None:active=False;x=orient(96,ss)
                                step(x,reaction(tick-1,j,-ss))
                                if min(eng.read_life(r))==0:break
                            a,b=state()[-2:]
                            u=min(1,max(0,.5+((k-b)-(h-a))/104))
                            out.append(dict(lag=lag,side=side,act=act,first_gap=first,send_gap=g,d=d,sha=sha,
                                arm=arm,reply=j,loss=h-a,deal=k-b,utility=u,events=' '.join(opt.ev)))
                    print('cellset',lag,side,act,first,g,len(out),flush=True)
                    with (B/'branches.csv').open('w',newline='') as f:
                        w=csv.DictWriter(f,fieldnames=list(out[0]));w.writeheader();w.writerows(out)
    print('FINISHED',len(seen),len(out))
if __name__=='__main__':eng.launch(run)
