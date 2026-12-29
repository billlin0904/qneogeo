"""Fork each real standing-C vote independently, preserving PPO context and RNG."""
import copy
import csv
import json
import sys
from pathlib import Path

import numpy as np
import torch
from single_live import MODEL, Driver, PunishDriver, ConfirmC, Match, load, pick
from lab import digest, signed
from check_punish import write


def branch(m, old, net, rng, frame):
    snap = m.dir / 'vote.state'
    m.c.save(snap)
    d = PunishDriver(m, old.book)
    d.frames = old.frames
    d.history = old.history.copy()
    d.memory = copy.deepcopy(old.memory)
    d.wake = old.wake
    pad, _, info = pick(d, net, copy.deepcopy(rng))
    assert info['action']=='poke' and isinstance(d.current, ConfirmC)
    opt = d.current
    h0, p0, _, _, gap, _, meter, *_ = m.sample()
    records = []
    pads = []
    prev = p0
    side = m.face()
    for t in range(125):
        pads.append(pad)
        done = d.tick(pad)
        h,p,x,y,_,combo,bar,*_ = m.sample()
        if p < prev:
            records.append(dict(frame=frame+t, act=x, combo=combo, damage=prev-p,
                                height=signed(m.r,m.me+38)-signed(m.r,m.them+38),
                                crossed=side != m.face()))
        prev = p
        if done:
            break
        pad = d.poll()
        if pad is None or d.forced is not None:
            break
    result = dict(frame=frame, cpu=m.r[m.them+112], gap=gap, stock=meter, route=opt.route,
                  damage=p0-p, taken=h0-h, after_stock=bar, hits=json.dumps(records),
                  p1=json.dumps(pads))
    m.c.load(snap)
    return result


def run(src, dest):
    torch.set_num_threads(1)
    meta = json.loads((src/'manifest.json').read_bytes())
    assert meta['model_sha256']==digest(MODEL/'model/chizuru_ppo.pt')
    net, book = load(MODEL)
    rng = np.random.default_rng(meta['seed'])
    rows = []
    decisions = 0
    with Match() as m, (src/'frames.csv').open() as f:
        m.me,m.them,m.side = 0x8100,0x8300,0
        for _ in range(meta['intro']):
            m.step(0)
        for i,r in enumerate(csv.DictReader(f),1):
            assert i==int(r['frame']) and int(r['p2'])==0
            if not int(r['round_frame']):
                m.step(int(r['p1']))
                continue
            if int(r['round_frame'])==1:
                old = Driver(m,book)
            old.events.clear()
            k = old.poll()
            assert (k is None)==bool(int(r['new_decision'])), i
            if k is None:
                if r['action']=='poke':
                    rows.append(branch(m,old,net,rng,i))
                k,_,choice = pick(old,net,rng)
                decisions += 1
                assert choice['action']==r['action'], i
            assert k==int(r['p1']), i
            old.tick(k)
            assert tuple(m.sample()[:7])==tuple(int(r[j]) for j in
                       'hp opp_hp my_act opp_act gap combo meter'.split()), i
    write(dest/'live_c.csv',rows)
    print('frames',i,'policy votes',decisions,'standing C',len(rows))
    for r in rows:
        hits = json.loads(r['hits'])
        if hits and hits[0]['act']==98:
            print(r['frame'],r['route'],r['damage'],r['taken'],[h['combo'] for h in hits])
        if '_6A' in r['route']:
            assert hits[0]['act']==98 and abs(hits[0]['height'])<=3
        if len(hits)>1:
            assert [h['combo'] for h in hits]==[1,2,3]
            assert [h['act'] for h in hits]==[98,212,178 if r['stock'] else 142]


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
