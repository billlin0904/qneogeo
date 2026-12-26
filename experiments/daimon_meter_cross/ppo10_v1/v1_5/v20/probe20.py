import engine18
from engine18 import *
def test(c,r,net,neutral):
    for side in (0,1):
        setup(c,r,side,108,0,0)
        r[0x8471-side*512]=1-side
        for _ in range(66):c.step(0,0)
        st=Path(engine18.tmp)/'a.state';c.save(st)
        def pair():return fighters(r)[::1-2*side]
        def step(m):c.step(m,0) if side else c.step(0,m)
        print('pair',side,pair())
        for x in (64,128,96,160,32):
            for delay in (0,1,5):
                c.load(st)
                hist=[]
                for n in range(20):
                    step(x if n<delay else x|(256 if x<96 or x==128 else 512) if n<delay+5 else 0)
                    d,p=pair()
                    if not hist or hist[-1][1]!=p.animation:hist.append((n,p.animation,p.x))
                print('probe',side,x,delay,hist)
launch(test)
