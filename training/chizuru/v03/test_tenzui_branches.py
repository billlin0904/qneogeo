"""Offline-only original '98 checks. Live controller never sets opponent inputs."""
import csv
import json
import sys
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from tenzui import TenzuiDriver, STARTERS, attach
from strategy import Book, Match, INDEX, ROOT, edge, guard, NAMES, predict, load
from calibrate import setup
from lab import flip, digest
from hashlib import sha256
from branches import CPUS, trial, rows, defend
from check_punish import write


def front(m, d, name='poke', defense='after'):
    # First hit is open, then hold low guard. Test overrides end before wake.
    orig = m.step
    hits = []
    h0, p0 = m.sample()[:2]
    prev = p0
    def dummy(pad):
        other = 96 if defense=='blocked' or (defense=='after' and prev<p0) else 0
        orig(pad, flip(other) if m.face() else other)
    if defense != 'cpu':
        m.step = dummy
    try:
        key = d.choose(INDEX[name])
        for t in range(200):
            done = d.tick(key)
            h,p,x,y,g,q,b,*_ = m.sample()
            if p < prev:
                hits.append([t+1,x,q,prev-p])
            prev = p
            key = d.poll()
            if done or key is None:
                break
        else:
            raise RuntimeError('no return to neutral')
    finally:
        m.step = orig
    complete = [(x,q) for _,x,q,_ in hits]==[(STARTERS[name],1),(212,2),(142,3),(158,4)]
    return dict(action=name,defense=defense,complete=int(complete),first_free=t+1,x=x,y=y,
                age=t+1-hits[-1][0] if complete else -1,gap=g,edge=edge(m),stock=b,
                dmg=p0-p,taken=h0-h,hits=json.dumps(hits),sent=int('confirmed_142' in d.events))


def clock(m):
    state = m.dir/'neutral.state'
    m.c.save(state)
    pose = None
    for t in range(90):
        m.step(0)
        y = m.sample()[3]
        if y in (72,73):
            pose = y
        elif pose:
            m.c.load(state)
            return t,pose,y
    m.c.load(state)
    return -1,-1,-1


def roster(m, book, cpu, side, wall):
    setup(m,cpu,side,wall,0,0)
    st = m.dir/'approach.state'
    m.c.save(st)
    for name in STARTERS:
        for defense in ('after','blocked'):
            m.c.load(st)
            d = TenzuiDriver(m,book)
            row = front(m,d,name,defense)
            w,pose,final = clock(m) if row['complete'] else (-1,-1,-1)
            yield dict(cpu=cpu,side=side,wall=wall,**row,w=w,pose=pose,final=final)


def grid(m,book,cpu,side,wall):
    setup(m,cpu,side,wall,0,0)
    row = front(m,TenzuiDriver(m,book))
    assert row['complete']
    w,pose,final = clock(m)
    assert pose==73 and final==0 and w>=30
    for bar in (0,1):
        # Isolate the stock available at wake, after the exact same 4 hits.
        m.r[m.me+0x1e2] = bar
        state = m.dir/f'fork-{bar}.state'
        m.c.save(state)
        fid = sha256(bytes(m.r)).hexdigest()
        for name in rows('wake',wall,bar):
            ds = ['stand','low','jab','jump6','hitguard']
            if cpu in (0,27):
                ds.append('dp')
            for defense in ds:
                r = trial(m,state,cpu,side,wall,bar,'wake',name,defense,w,fid)
                r['context'] = f'ten-{wall}-{bar}'
                # Discard the preceding 4-HIT display until a new hit occurs.
                r['peak'] = max([0]+[hit[2] for hit in json.loads(r['hits'])])
                yield r
        m.c.load(state)


def integrated(m, net, book, cpu, side, wall):
    import numpy as np
    setup(m,cpu,side,wall,0,0)
    seed = 981700 + cpu*4+side*2+wall
    st = m.dir/'entry.state'
    m.c.save(st)
    for bar in (0,1):
        m.c.load(st)
        d = TenzuiDriver(m,book)
        if bar:
            # Fixture only: enter the meter branch by forcing the standard
            # 2C clone route with one stock, not a sampled opening choice.
            m.r[m.me+0x1e2]=1
        name = 'mid_clone' if bar else 'poke'
        r = front(m,d,name)
        assert r['complete'] and d.wake>0 and d.ten_game==f'ten-{wall}-{bar}', (cpu,side,wall,r)
        prob,_ = predict(net,d.observe())
        assert abs(prob.sum()-1)<1e-5 and all(NAMES[i].startswith('wake_') for i in np.flatnonzero(prob))
        i = int(np.random.default_rng(seed).choice(len(NAMES),p=prob.astype(float)/prob.astype(float).sum()))
        w,ctx = d.wake,d.ctx
        defense = 'low' if (cpu+side+wall)%2 else 'stand'
        p = defend(defense,w,'wake')
        start = m.sample()[1]
        pad = d.choose(i)
        orig = m.step
        def dummy(key):
            orig(key,flip(p[t]) if m.face() else p[t])
        m.step = dummy
        try:
            for t in range(178):
                if d.tick(pad):
                    break
                pad = d.poll() if d.current else None
                if pad is None:
                    pad = guard(m)
        finally:
            m.step = orig
        assert d.updates<=1
        yield dict(cpu=cpu,side=side,wall=wall,bar=bar,seed=seed,w=w,ctx=ctx,action=d.name,
                   defense=defense,observed=d.memory.log[-1][1] if d.updates else '',
                   updates=d.updates,damage=start-m.sample()[1],prob=float(prob[i]),
                   distribution=json.dumps({NAMES[i]:float(prob[i]) for i in np.flatnonzero(prob)}))


def worker(task, path, i, n):
    if task=='integrated':
        import torch
        torch.set_num_threads(1)
        net,book = load(ROOT/'runs/v03')
        attach(book)
    else:
        book = Book(ROOT/'runs/v03')
    records = []
    with Match() as m:
        if task=='grid':
            assert n==6
            for wall in (0,1):
                records.extend(grid(m,book,CPUS[i//2],i%2,wall))
            write(path/f'{i}.csv',records)
            return
        assert task in ('roster','integrated')
        for cpu in range(i,38,n):
            for side in (0,1):
                for wall in (0,1):
                    if task=='integrated':
                        records.extend(integrated(m,net,book,cpu,side,wall))
                    else:
                        records.extend(roster(m,book,cpu,side,wall))
    write(path/f'{i}.csv',records)


def batch(task, path, n):
    path.mkdir(exist_ok=False)
    def run(i):
        with (path/f'{i}.log').open('xb') as f:
            subprocess.run([sys.executable,'-X','utf8','-B',__file__,task,str(path),str(n),str(i)],
                           stdout=f,stderr=subprocess.STDOUT,check=True)
        with (path/f'{i}.csv').open() as f:
            return list(csv.DictReader(f))
    with ThreadPoolExecutor(n) as pool:
        data = sum(pool.map(run,range(n)),[])
    write(path/'combined.csv',data)
    print(task, len(data))


if __name__=='__main__':
    _, task, dest, count, *part = sys.argv
    if part:
        worker(task,Path(dest).resolve(),int(part[0]),int(count))
    else:
        batch(task,Path(dest).resolve(),int(count))
