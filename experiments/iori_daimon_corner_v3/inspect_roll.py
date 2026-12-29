"""Inspect roll finish frames. Never used in play."""
from cases import *
def scan(c,tape,frame,delay):
    step=0
    old=None
    for t,row in enumerate(tape[frame:frame+70],1):
        d,i=fb.fighters(c.ram())
        face=128 if i.x<d.x else 64
        key=int(row['iori_pad']) if t<delay else 321 if t<delay+4 else fb.guard(i,d)
        c.step(int(row['daimon_pad']),key)
        d,i=fb.fighters(c.ram())
        if i.animation!=old or (step and t-step in (25,27,29,31,32,33,34,35)):
            if not step and i.animation in (51,57):step=t
            print(frame,t,t-step,i.animation,d.animation,d.y-i.y,d.x-i.x,hex(i.routine))
            old=i.animation
if __name__=='__main__':
    tape=[r for r in ref.rows(SETS['holdout']/'frames.csv') if r['round']=='4']
    with lab() as c:
        for f in [1113,1157,1310]:
            c.load(HERE/f'cases/holdout-04-{f}.state')
            scan(c,tape,f,1 if f==1113 else 10)
