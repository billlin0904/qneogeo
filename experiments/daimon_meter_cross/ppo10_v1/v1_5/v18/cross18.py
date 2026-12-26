"""Diagnose the three missed validation jump-ins. No re-training or live changes."""
from engine18 import *
from guard18 import contact
import engine18
def run(c,r,net,neutral):
    side=1
    setup(c,r,side,126,20,0);r[0x8271]=0
    for _ in range(72):c.step(0,0)
    for j in range(90):
        p,d=fighters(r);g=abs(d.x-p.x)
        if abs(g-89)<3:break
        c.step(0,orient(128 if g>89 else 64,face(p,d)))
    for j in range(18):c.step(0,0)
    p,d=fighters(r);assert abs(p.x-d.x)==89
    s0=face(p,d);st=Path(engine18.tmp)/'start.state';c.save(st)
    with (B18/'results'/'choi.csv').open('w',newline='') as out:
        w=csv.writer(out);w.writerow('policy f d_act p_act d_x p_x delta key hurt block'.split())
        for mode in ('live','keep','reverse','early1','early2','early3','early4','early5','early6','early7'):
            c.load(st);loss0=read_life(r)[0]
            seq=[144]*2+[0]*15+[512]*5+[32]*26+[288]*9
            seen=[]
            for j,x in enumerate(seq[:35]):
                p,d=fighters(r);s=face(p,d)
                if mode=='keep':s=s0
                if mode=='reverse':s=-s0
                if mode.startswith('early') and j+1>=31-int(mode[-1]):s=-s0
                a=orient(64,s) if p.animation>=80 or 26<=d.animation<=38 else 0
                prev=r[0x8425];c.step(orient(x,-s0),a)
                flags=r[0x83e2]&96 if contact(prev,r[0x8425]) else 0
                if flags:seen.append((j+1,flags))
                w.writerow([mode,j+1,d.animation,p.animation,d.x,p.x,p.x-d.x,a,int(flags==96),int(flags==32)])
            print('CASE',mode,loss0-read_life(r)[0],seen)
if __name__=='__main__':launch(run)
