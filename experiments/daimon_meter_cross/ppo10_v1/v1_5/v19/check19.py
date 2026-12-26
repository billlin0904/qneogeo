"""Independent cross-ACT guard continuity probes; never used for policy selection."""
from engine18 import *
import engine18
from types import SimpleNamespace as NS
from guard18 import contact
from live18 import Guard
from live19 import Cross
B19=Path(__file__).resolve().parent

def run(c,r,net,neutral):
    shard,n=map(int,sys.argv[2:4]);tmp=Path(engine18.tmp)
    for ch,ex in roster[shard::n]:
        file=B19/'results'/f'seq-{ch:02d}-{ex}.csv'
        if file.exists():continue
        with file.with_suffix('.part').open('w',newline='') as out:
            w=csv.writer(out)
            w.writerow('ch ex side lag gap route delay arm hits blocks damage contacts'.split())
            for side in (0,1):
                db=0x8100+512*side
                def pair():return fighters(r)[::1-2*side]
                def drive(a,b):c.step(b,a) if side else c.step(a,b)
                for lag in (126,137,140,134,142,144):
                    setup(c,r,side,lag,ch,ex)
                    r[0x8471-512*side]=1-side
                    for _ in range(72):drive(0,0)
                    d,p=pair()
                    if d.hp==p.hp==103 and d.animation<25 and (p.animation<25 or p.animation==79):break
                else:raise RuntimeError((ch,ex,side))
                base=tmp/'start.state';c.save(base)
                st=tmp/'ready.state'
                for desired in (36,89):
                    c.load(base)
                    for j in range(90):
                        d,p=pair();g=abs(d.x-p.x)
                        if abs(g-desired)<3:break
                        drive(orient(128 if g>desired else 64,face(p,d)),0)
                    for j in range(18):drive(0,0)
                    d,p=pair();g0=abs(d.x-p.x);s0=face(p,d);c.save(st)
                    if desired==36:
                        tests=[('2A-2D',dt,[32]*8+[33]*6+[32]*dt+[544]*8) for dt in (11,16,21)]
                        tests+=[('2A-2B',dt,[32]*8+[33]*6+[32]*dt+[288]*8) for dt in (10,15)]
                    else:
                        tests=[('hopD-2B',dt,[144]*2+[0]*15+[512]*5+[32]*dt+[288]*9) for dt in (16,21,26)]
                    for route,dt,seq in tests:
                        for arm in ('guard18','guard19'):
                            c.load(st)
                            e=NS(r=bytearray(65536))
                            actor=NS(action='stand_guard',events=[],bot=NS(pending=[]),super_keys=[],reply=NS(active=False))
                            guard=Guard();cross=Cross();seen=[];loss0=read_life(r)[1-side];hist=[]
                            for j,x in enumerate(seq+[0]*23):
                                d,p=pair();e.d=d;e.p=p;s=face(p,d)
                                e.r[0x82d7]=ex;e.r[0x8425]=r[db+0x125];e.r[0x83e2]=r[db+0xe2]
                                dy=int.from_bytes(r[0x8126:0x8128],'little',signed=True)-int.from_bytes(r[0x8326:0x8328],'little',signed=True)
                                dy=dy if side else -dy
                                e.hist=[(0,d.animation,p.animation,abs(p.x-d.x),dy,d.hp,p.hp)]
                                guard.advance(e)
                                # Stand still while there is no attack. Force a standing guard request on attacks.
                                a=orient(64,s) if p.animation>=80 or 26<=d.animation<=38 else 0
                                actor.action='stand_guard'
                                a=guard.adjust(actor,e,a)
                                if arm=='guard19':a=cross.adjust(actor,e,a)
                                drive(a,orient(x,-s0))
                                da,pa=pair()
                                if contact(e.r[0x8425],r[db+0x125]):
                                    flags=r[db+0xe2]&96
                                    if flags==32 and 26<=da.animation<=38:tag='B'
                                    elif flags==96:tag='H'
                                    else:tag='?'
                                    seen.append(f'{j+1}/{p.animation}/{tag}')
                            w.writerow([ch,ex,side,lag,g0,route,dt,arm,sum(s.endswith('H') for s in seen),sum(s.endswith('B') for s in seen),loss0-read_life(r)[1-side],' '.join(seen)])
                print('checked',ch,ex,side,flush=True)
        file.with_suffix('.part').replace(file)
if __name__=='__main__':launch(run)


