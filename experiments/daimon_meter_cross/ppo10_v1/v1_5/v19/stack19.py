"""Integration replay of both defensive layers with the same requested guard."""
from engine18 import *
import engine18
from sweep19 import scripts,B19,BUTTONS
from types import SimpleNamespace as NS
from guard18 import contact
from live18 import Guard
from live19 import Cross

def run(c,r,net,neutral):
    shard,n=map(int,sys.argv[2:4]);tmp=Path(engine18.tmp)
    for ch,ex in roster[shard::n]:
        file=B19/'results'/f'stack-{ch:02d}-{ex}.csv'
        if file.exists():continue
        with file.with_suffix('.part').open('w',newline='') as out:
            w=csv.writer(out)
            w.writerow('ch ex side lag desired actual jump key press version tick act opt switch cross result frame cost'.split())
            for side in (0,1):
                db=0x8100+512*side;pb=0x8300-512*side
                def pair():return fighters(r)[::1-2*side]
                def drive(a,b):c.step(b,a) if side else c.step(a,b)
                for lag in (137,140,142,144):
                    setup(c,r,side,lag,ch,ex)
                    r[pb+0x171]=1-side
                    for _ in range(72):drive(0,0)
                    d,p=pair()
                    if d.hp==p.hp==103 and d.animation<25 and (p.animation<25 or p.animation==79):break
                else:raise RuntimeError((ch,ex,side))
                base=tmp/'start.state';c.save(base)
                ready=tmp/'ready.state';desired0=-1
                for desired,route,button,at,_ in scripts('holdout'):
                    if desired!=desired0:
                        c.load(base)
                        for _ in range(90):
                            d,p=pair();g=abs(d.x-p.x)
                            if abs(g-desired)<3:break
                            drive(orient(128 if g>desired else 64,face(p,d)),0)
                        for _ in range(18):drive(0,0)
                        d,p=pair();g0=abs(d.x-p.x);s0=face(p,d);c.save(ready)
                        desired0=desired
                    length=2 if route=='hop' else 8
                    seq=[144]*length+[0]*(at-length)+[BUTTONS[button]]*5+[0]*30
                    for version in (18,19):
                        c.load(ready)
                        e=NS(r=bytearray(65536))
                        actor=NS(action='stand_guard',events=[],bot=NS(pending=[]),super_keys=[],reply=NS(active=False))
                        guard=Guard();cross=Cross()
                        changed=tick=act0=opt=flipped=impact=0;outcome='none'
                        for j,key in enumerate(seq):
                            d,p=pair();e.d=d;e.p=p;s=face(p,d);act=p.animation
                            x=p.x-d.x
                            if x*s0<0 and not flipped:flipped=j+1
                            e.r[0x82d7]=ex;e.r[0x8425]=r[db+0x125];e.r[0x83e2]=r[db+0xe2]
                            y=int.from_bytes(r[pb+38:pb+40],'little',signed=True)-int.from_bytes(r[db+38:db+40],'little',signed=True)
                            e.hist=[(0,d.animation,act,abs(x),y,d.hp,p.hp)]
                            guard.advance(e)
                            actor.action='stand_guard'
                            a=orient(64,s) if act>=80 or 26<=d.animation<=38 else 0
                            a=guard.adjust(actor,e,a)
                            if version==19:
                                old=a
                                a=cross.adjust(actor,e,a)
                                if cross.used and not tick:
                                    tick=j+1;act0=act;opt=cross.plan[0] if cross.plan else 0
                                if a!=old and not changed:changed=j+1
                            stop=r[db+0x125];drive(a,orient(key,-s0))
                            if contact(stop,r[db+0x125]):
                                flags=r[db+0xe2]&96;after=pair()[0]
                                outcome='block' if flags==32 and 26<=after.animation<=38 else 'hurt' if flags==96 else 'other'
                                impact=j+1;break
                            if j>at+6 and y>=0 and act<80:break
                        cost=104-read_life(r)[1-side]
                        w.writerow([ch,ex,side,lag,desired,g0,route,button,at,version,tick,act0,opt,changed,flipped,outcome,impact,cost])
                print('stack',ch,ex,side,flush=True)
        file.with_suffix('.part').replace(file)
if __name__=='__main__':launch(run)
