"""Original AES. Drill inputs and stock setup stay in this offline harness."""
import csv
import json
import sys
import subprocess
from pathlib import Path
from hashlib import sha256
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import torch
from strategy import Match, Book, load, predict, NAMES, INDEX, ROOT, Action, edge, guard
from seal_wake import SealDriver, PREFIX, adjust, enable
from lab import flip, mask
from branches import CPUS, defend, rows
from test_tenzui_branches import clock, setup, write


def entry(m,d,mode):
    original = m.step
    before = prev = m.sample()[1]
    hits = []
    tech_at = None
    def dummy(k):
        other = 96 if prev < before or mode=='blocked' else 0
        if mode=='ab' and len(hits)==3:
            other = 257 if t%2 else 0
        original(k,flip(other) if m.face() else other)
    m.step = dummy
    try:
        k = d.choose(INDEX['low_seal'])
        for t in range(200):
            assert not d.tick(k)
            h,p,x,y,g,q,bar,*_ = m.sample()
            if p<prev:
                hits.append([t+1,x,q,prev-p])
            if y==69 and not tech_at:
                tech_at=t+1
            prev=p
            k=d.poll()
            if k is None:
                break
        else:
            raise RuntimeError('no decision')
    finally:
        m.step=original
    ok = tuple((x,q) for _,x,q,_ in hits)==PREFIX
    return dict(mode=mode,complete=int(ok),first_free=t+1,x=x,y=y,age=t+1-hits[-1][0] if ok else -1,
                gap=g,edge=edge(m),bar=bar,damage=before-p,tech=tech_at or 0,hits=json.dumps(hits),
                armed=d.ten_game)


def practice(m,book,cpu,side,wall):
    setup(m,cpu,side,wall,0,1)
    start=m.dir/'start.state'
    m.c.save(start)
    for mode in ('after','ab','blocked'):
        m.c.load(start)
        d=SealDriver(m,book)
        info=entry(m,d,mode)
        w,pose,final=clock(m) if info['complete'] and not info['tech'] else (-1,-1,-1)
        yield dict(cpu=cpu,side=side,wall=wall,w=w,pose=pose,final=final,**info)


def play(m,state,wall,w,name,response):
    m.c.load(state)
    h0,p0=m.sample()[:2]
    a=adjust(Action(m,name,w),wall)
    control=defend(response,w,'wake')
    prev=p0
    hits=[]
    thrown=False
    for t in range(178):
        k=a.next(m)
        other=control[t]
        m.step(guard(m) if k is None else k,flip(other) if m.face() else other)
        h,p,x,y,g,q,b,*_=m.sample()
        if p<prev:
            hits.append([t-w,x,q,prev-p])
        if y==424 and x in (208,209,210):
            thrown=True
        prev=p
        if not h or not p:
            break
    return dict(action=name,response=response,damage=p0-p,taken=h0-h,net=p0-p-h0+h,
                throw=int(thrown),hits=json.dumps(hits))


def grid(m,book,cpu,side,wall):
    setup(m,cpu,side,wall,0,1)
    info=entry(m,SealDriver(m,book),'after')
    w,pose,final=clock(m)
    assert info['complete'] and pose==73 and final==0
    st=m.dir/'wake.state'
    for bar in (0,1):
        m.r[m.me+0x1e2]=bar
        fid=sha256(bytes(m.r)).hexdigest()
        m.c.save(st)
        for name in rows('wake',wall,bar):
            for response in ('stand','low','jab','jump6'):
                yield dict(cpu=cpu,side=side,wall=wall,bar=bar,w=w,state=fid,
                           **play(m,st,wall,w,name,response))
        m.c.load(st)


def integrated(m,net,book,cpu,side,wall):
    setup(m,cpu,side,wall,0,1)
    start=m.dir/'start.state'
    m.c.save(start)
    for mode,bar in [('after',0),('after',1),('blocked',1),('ab',0)]:
        m.c.load(start)
        m.r[m.me+0x1e2]=2 if mode=='after' and bar else 1
        d=SealDriver(m,book)
        info=entry(m,d,mode)
        tag=d.ten_game
        seed=982000+cpu*4+side*2+wall
        w=d.wake
        if mode=='after':
            assert w>0 and tag==f'seal-{wall}-{bar}',(cpu,side,wall,info)
            assert info['bar']==bar
        else:
            assert not w and not tag
            assert (mode=='ab' and info['tech']) or (mode=='blocked' and not info['damage'] and info['bar']==1)
        probs,_=predict(net,d.observe())
        assert all(NAMES[j].startswith('wake_')==(mode=='after') for j in np.flatnonzero(probs))
        response='stand' if (cpu+side+wall)%2 else 'low'
        idx=int(np.random.default_rng(seed).choice(len(probs),p=probs.astype(float)/probs.astype(float).sum()))
        damage=0
        if mode=='after':
            controls=defend(response,w,'wake')
            k=d.choose(idx)
            prev=m.sample()[1]
            original=m.step
            def dummy(pad):
                original(pad,flip(controls[t]) if m.face() else controls[t])
            m.step=dummy
            try:
                for t in range(178):
                    if d.tick(k):
                        break
                    k=d.poll() if d.current else None
                    if k is None:
                        k=guard(m)
            finally:
                m.step=original
            damage=prev-m.sample()[1]
        yield dict(cpu=cpu,side=side,wall=wall,seed=seed,mode=mode,bar=info['bar'],tech=info['tech'],
                   tag=tag,w=w,action=NAMES[idx],prob=float(probs[idx]),response=response if tag else '',
                   damage=damage,updates=d.updates,observed=d.memory.log[-1][1] if d.updates else '')


def worker(task,root,i):
    torch.set_num_threads(1)
    if task=='integrated':
        net,book=load(ROOT/'runs/v03')
        enable(book)
    else:
        book=Book(ROOT/'runs/v03')
    results=[]
    with Match() as m:
        if task=='grid':
            for wall in (0,1):
                results.extend(grid(m,book,CPUS[i//2],i%2,wall))
        else:
            for cpu in range(i,38,6):
                for side in (0,1):
                    for wall in (0,1):
                        records = (practice(m,book,cpu,side,wall) if task=='practice'
                                   else integrated(m,net,book,cpu,side,wall))
                        results.extend(records)
    write(root/f'{i}.csv',results)


if __name__=='__main__':
    task=sys.argv[1]
    assert task in ('practice','grid','integrated')
    root=Path(sys.argv[2]).resolve()
    if len(sys.argv)>3:
        worker(task,root,int(sys.argv[3]))
    else:
        root.mkdir(exist_ok=False)
        def run(i):
            with (root/f'{i}.log').open('xb') as f:
                subprocess.run([sys.executable,'-X','utf8','-B',__file__,task,str(root),str(i)],
                               stdout=f,stderr=subprocess.STDOUT,check=True)
            with (root/f'{i}.csv').open() as f:
                return list(csv.DictReader(f))
        with ThreadPoolExecutor(6) as pool:
            data=sum(pool.map(run,range(6)),[])
        write(root/'combined.csv',data)
        print(task,len(data))
