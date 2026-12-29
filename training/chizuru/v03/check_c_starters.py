"""Compare real C votes from identical replay states. Opponent is the original CPU."""
from pathlib import Path
import csv
import json
import sys
import torch

from check_punish import write, Match, Book, ROOT
from seal_wake import SealDriver, enable
from punish import ConfirmC
from lab import signed
from strategy import guard


def branch(m, book, row, start):
    h0,p0,x0,y0,gap,_,bar,*_=m.sample()
    height=signed(m.r,m.me+38)-signed(m.r,m.them+38)
    d=SealDriver(m,book)
    opt=ConfirmC(m,start=='2C')
    d.name=opt.name
    d.current=opt
    last=p0
    hits=[]
    acts=[]
    for t in range(120):
        k=d.poll() if d.current or d.follow else None
        done=d.tick(guard(m) if k is None else k)
        h,p,x,y,_,combo,*_=m.sample()
        if not acts or acts[-1]!=x:
            acts.append(x)
        if last>p:
            hits.append((t+1,x,combo,last-p))
        last=p
        if done:
            break
    return dict(frame=row['frame'],stage=row['stage'],cpu=row['cpu'],action=row['action'],
                x=x0,y=y0,gap=gap,height=height,bar=bar,start=start,route=opt.route,
                first=hits[0][1] if hits else '',acts=json.dumps(acts),hits=json.dumps(hits),
                linked=int(len(hits)>1 and hits[1][1:3]==(212,2)),
                net=p0-p-(h0-h),damage=p0-p,taken=h0-h)


def run(src,dest,stop):
    torch.set_num_threads(1)
    book=Book(ROOT/'runs/v03')
    enable(book)
    meta=json.loads((src/'manifest.json').read_bytes())
    trials=[]
    with Match() as m, (src/'frames.csv').open() as f:
        m.me,m.them,m.side=0x8100,0x8300,0
        for _ in range(meta['intro']):
            m.step(0)
        pivot=m.dir/'starter.state'
        for row in csv.DictReader(f):
            frame=int(row['frame'])
            if frame>stop:
                break
            if row['new_decision']=='1' and row['action'] in ('poke','quick'):
                m.c.save(pivot)
                for start in ('5C','2C'):
                    trials.append(branch(m,book,row,start))
                    m.c.load(pivot)
            m.step(int(row['p1']))
            if int(row['round_frame']):
                assert m.sample()[:7]==tuple(int(row[k]) for k in
                       'hp opp_hp my_act opp_act gap combo meter'.split()),frame
    write(dest,trials)
    for t in trials:
        if t['linked']:
            print(t['frame'],t['gap'],t['action'],t['start'],t['hits'],t['taken'])


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]))
