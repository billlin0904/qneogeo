"""Offline sensitivity check. Use the rerun tables and observed responses only."""
import copy
import csv
import json
import sys
from hashlib import sha256
from pathlib import Path

import numpy as np
import torch

from check_seal_wake import (CPUS, Match, ROOT, INDEX, SealDriver, defend, enable,
                             entry, flip, guard, load, predict, setup)
from strategy import Memory, MIX


def save(path, records):
    with path.open('x', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(records[0]))
        w.writeheader()
        w.writerows(records)


def sample_response(d, answer):
    """Run a single controlled branch. Only the test dummy sees 'answer'."""
    m, w = d.m, d.wake
    d.observe()
    probe = dict(stand='wake_overhead', low='wake_low').get(answer, 'wake_bait')
    pad = d.choose(INDEX[probe])
    cmds = defend(answer, w, 'wake')
    step = m.step
    try:
        for t in range(w+41):
            other = flip(cmds[t]) if m.face() else cmds[t]
            m.step = lambda key: step(key, other)
            if d.tick(pad) or d.updates:
                break
            pad = d.poll()
            if pad is None:
                pad = guard(m)
    finally:
        m.step = step
    return probe, d.memory.log


def sensitivity(net, d, event):
    """Keep the state and PPO history identical. Only vary observed evidence."""
    table, response, age, act = event
    t = d.book.tables[table]
    assert table == d.ten_game
    d.memory = Memory()
    base, _ = predict(net, d.observe())
    ix = t['ix']
    for n in range(1,5):
        d.memory.start(table,t,d.wake)
        d.memory.see(act,age,d.m.r[d.m.them+112])
        assert d.memory.updates == n and d.memory.log[-1] == event
        if n not in (1,4):
            continue
        p, _ = predict(net,d.observe())
        assert set(d.memory.counts)=={'seal'}
        g = d.last_game
        assert abs(g['evidence'] - sum(.85**i for i in range(n))) < 1e-5
        assert np.allclose(p-base,d.delta,atol=2e-7)
        assert max((base[ix]-p[ix]) @ t['M']) <= .04*MIX+1e-6
        for label,i in zip(t['actions'],ix):
            yield dict(history=response,n=n,posterior=json.dumps(g['q']),lam=g['lam'],
                       capped=g['capped'],action=label,before=float(base[i]),after=float(p[i]),
                       delta_pp=100*float(p[i]-base[i]))


def run(root):
    torch.set_num_threads(1)
    net,book = load(ROOT/'runs/v03')
    enable(book,root/'seal_tables.json')
    observations,changes = [],[]
    with Match() as m:
        st=m.dir/'after.state'
        for cpu in CPUS:
            for side in range(2):
                for wall in range(2):
                    for bar in range(2):
                        setup(m,cpu,side,wall,0,1)
                        m.r[m.me+0x1e2] = 1+bar
                        original=SealDriver(m,book)
                        check=entry(m,original,'after')
                        key=f'seal-{wall}-{bar}'
                        assert check['complete'] and original.ten_game==key
                        m.c.save(st)
                        fid=sha256(bytes(m.r)).hexdigest()
                        common=dict(game=key,cpu=cpu,side=side,state=fid)
                        for answer in book.tables[key]['columns']:
                            m.c.load(st)
                            d=copy.deepcopy(original,{id(m):m,id(book):book})
                            probe,log=sample_response(d,answer)
                            assert len(log)<=1
                            event=log[0] if log else (key,'','','')
                            observations.append(dict(**common,probe=probe,script=answer,
                                                     seen=event[1],age=event[2],act=event[3]))
                            if event[1]==answer:
                                m.c.load(st)
                                assert sha256(bytes(m.r)).hexdigest()==fid
                                d=copy.deepcopy(original,{id(m):m,id(book):book})
                                changes.extend(dict(**common,**r) for r in sensitivity(net,d,event))
    save(root/'observed.csv',observations)
    save(root/'posterior.csv',changes)
    print('probes',len(observations),'recognized',sum(r['seen']==r['script'] for r in observations),
          'missing',sum(not r['seen'] for r in observations),'probability rows',len(changes))


if __name__=='__main__':
    run(Path(sys.argv[1]))
