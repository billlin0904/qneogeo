"""After actual hits, sweep 6A timing without modifying the live input stream."""
import csv
import json
from pathlib import Path
import sys

from check_punish import write, Match, flip, mask
from lab import signed


def run(src, dest, stop, codes):
    meta = json.loads((src/'manifest.json').read_bytes())
    results = []
    with Match() as m, (src/'frames.csv').open() as f:
        m.me,m.them,m.side=0x8100,0x8300,0
        for _ in range(meta['intro']):
            m.step(0)
        pivot=m.dir/'hit.state'
        for row in csv.DictReader(f):
            frame=int(row['frame'])
            if frame>stop:
                break
            prev=m.sample()[1]
            m.step(int(row['p1']))
            if not int(row['round_frame']):
                continue
            h,p,x,y,gap,q,*_=m.sample()
            assert (h,p,x,y,gap,q)==tuple(int(row[k]) for k in
                   'hp opp_hp my_act opp_act gap combo'.split()),frame
            if x not in codes or p>=prev or not q or not p:
                continue
            height=signed(m.r,m.me+38)-signed(m.r,m.them+38)
            m.c.save(pivot)
            for delay in range(1,23):
                m.c.load(pivot)
                act=link=0
                for t in range(1,55):
                    pad=mask('6A') if delay<=t<delay+6 else 0
                    m.step(pad if m.face() else flip(pad))
                    a,b,u,v,_,combo,*_=m.sample()
                    if u==212 and not act:
                        act=t
                    if b<p and u==212 and combo==q+1 and not link:
                        link=t
                    if not a or not b:
                        break
                results.append(dict(frame=frame,action=row['action'],cpu=row['cpu'],act=x,
                           enemy=y,height=height,gap=gap,hit=q,life=p,delay=delay,
                           six_a=act,linked=link))
            m.c.load(pivot)
            print(frame,x,y,height,gap,'entered',sum(bool(r['six_a']) for r in results[-22:]),
                  'linked',sum(bool(r['linked']) for r in results[-22:]))
    write(dest,results)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]),
        tuple(map(int,sys.argv[4:])) or (98,99,106))
