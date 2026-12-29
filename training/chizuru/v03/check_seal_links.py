"""FBNeo probes. A dummy holds down-back from immediately after 2B connects."""
import csv
import json
import sys
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from calibrate import setup, Match
from lab import mask, flip
from options import BOOK
from moves import link
from check_punish import write


def play(m, seq, previous, start=0):
    events, acts, reset, block = [], [], None, None
    for t,k in enumerate(seq, start):
        g = 96 if previous<104 else 0
        m.step(flip(k) if m.side else k,flip(g) if m.face() else g)
        h,b,x,y,gap,q,bar,freeze,_ = m.sample()
        if not acts or acts[-1][1]!=x:
            acts.append((t+1,x))
        if b<previous:
            events.append((t+1,x,y,q,previous-b))
        if start and not q and reset is None:
            reset = t+1
        if not q and 26<=y<=38 and block is None and (b<previous or 0<freeze<128):
            block = t+1
        previous=b
    return events,acts,reset,block


def candidates():
    for k in 'ABCD':
        for first,hold in [(29,1),(33,2),(36,2)]:
            for gap in (2,4,6,7,8,9,10,11,12,14,16,20):
                p = [32]*4+[0]*107
                p[first-25-4*hold:first-25]=[mask(x) for x in '6321' for _ in range(hold)]
                link.put(p,first-25,'4'+k,min(6,gap-1))
                link.put(p,first-25+gap,k,3)
                link.put(p,65-25,'214'+('C' if k in 'AC' else 'D'))
                yield '63214'+k,first+1,gap,p
    for cmd in ('6A','623A','236A'):
        p = [32]*4+[0]*107
        link.put(p,4,cmd)
        yield cmd,30+2*(len(cmd)-2),0,p


def scan(m,cpu,side,wall):
    # Leave another stock available for the post-seal super control.
    setup(m,cpu,side,wall,0,2)
    base = m.dir/'start.state'
    m.c.save(base)
    p = BOOK['low_seal'][0]+[0]*155
    hits,*_ = play(m,p[:25],104)
    assert [(x,q) for _,x,_,q,_ in hits]==[(97,1)]
    st = m.dir/'low.state'
    m.c.save(st)
    for cmd,button,gap,keys in candidates():
        m.c.load(st)
        extra,acts,reset,blocked = play(m,keys,m.sample()[1],25)
        all_hits=hits+extra
        codes=[(x,q) for _,x,_,q,_ in all_hits]
        good=codes[:2]==[(97,1),(88,2)]
        yield dict(cpu=cpu,side=side,wall=wall,after='2A',cmd=cmd,button=button,delay=gap,
                   valid=int(good),reset=reset,blocked=blocked,hits=json.dumps(all_hits),
                   acts=json.dumps(acts),linked=int(good and len(codes)>=3 and codes[2][1]==3),
                   fourth=int(good and len(codes)>=4 and codes[3][1]==4))
    m.c.load(base)
    prefix,*_=play(m,p[:78],104)
    assert [(x,q) for _,x,_,q,_ in prefix]==[(97,1),(88,2),(178,3)]
    assert m.sample()[6] >= 1
    m.c.save(st)
    for cmd in ('214D','214C','63214D','63214A','623A','623C','236A','6A','2B','2D','5C','2C','5D','2141236A'):
        for tick in (78,96,110,121,127,131,134,136,138,140,142,144,146):
            m.c.load(st)
            inputs=[0]*130
            link.put(inputs,tick-78,cmd)
            if cmd.startswith('63214'):
                link.put(inputs,tick-78+17,cmd[-1],3)
            more,acts,reset,blocked=play(m,inputs,m.sample()[1],78)
            fourth=int(bool(more and more[0][3]==4))
            yield dict(cpu=cpu,side=side,wall=wall,after='seal',cmd=cmd,
                       button=tick+1+2*(len(cmd)-2),delay=tick+1-78,valid=1,
                       reset=reset,blocked=blocked,hits=json.dumps(prefix+more),
                       acts=json.dumps(acts),linked=fourth,fourth=fourth)


if __name__=='__main__':
    root=Path(sys.argv[1]).resolve()
    if len(sys.argv)==3:
        i=int(sys.argv[2])
        with Match() as m:
            rows=[r for wall in (0,1) for r in scan(m,(0,27,2)[i//2],i%2,wall)]
        write(root/f'{i}.csv',rows)
    else:
        root.mkdir(exist_ok=False)
        def worker(i):
            with (root/f'{i}.log').open('xb') as f:
                subprocess.run([sys.executable,'-X','utf8','-B',__file__,str(root),str(i)],
                               stdout=f,stderr=subprocess.STDOUT,check=True)
            with (root/f'{i}.csv').open() as f:
                return list(csv.DictReader(f))
        with ThreadPoolExecutor(6) as pool:
            data=sum(pool.map(worker,range(6)),[])
        write(root/'combined.csv',data)
        print(len(data))
