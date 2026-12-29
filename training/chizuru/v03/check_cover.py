"""Restore all Joe round starts. Branch each block before running three new full rounds."""
import csv
import json
from pathlib import Path
import sys
from copy import deepcopy
import torch
import numpy as np
from single_live import pick, MODEL
from cover_driver import GuardDriver, attach_cover
from cover import Cover,contact
from reach_c import ReachDriver
from seal_wake import enable
from strategy import Match,load,ROOT
from challenge import SEED
import cv2


def write(path,values):
    with path.open('x',encoding='utf-8-sig',newline='') as f:
        out=csv.DictWriter(f,fieldnames=list(values[0]))
        out.writeheader()
        out.writerows(values)


def advance(d,net,gen,choices,n):
    d.events.clear()
    key=d.poll()
    if key is None:
        key,_,c=pick(d,net,gen)
        choices.append(dict(round=n,f=d.frames+1,**c))
    done=d.tick(key)
    return key,done


def verify(src,out):
    torch.set_num_threads(1)
    cv2.setNumThreads(1)
    out.mkdir(parents=True,exist_ok=False)
    net,book=load(MODEL)
    enable(book)
    attach_cover(book)
    meta=json.loads((src/'manifest.json').read_bytes())
    original=json.loads((src/'results.json').read_bytes())
    gs=[g for g in original if g['cpu']==5]
    assert len(gs)==3
    rng=np.random.default_rng(SEED)
    votes={z['frame']:z for z in map(json.loads,(src/'decisions.jsonl').read_text().splitlines())}
    with (src/'frames.csv').open(encoding='utf8') as f:
        R=[None]+[{k:int(v) if v.lstrip('-').isdigit() else v for k,v in r.items()} for r in csv.DictReader(f)]
    starts={g['first']:g for g in gs}
    last_hit=-1000
    traces=[]
    updates=[]
    totals=[]
    decisions=[]
    anchors=[]
    with Match(True) as m:
        m.side,m.me,m.them=0,0x8100,0x8300
        for _ in range(meta['intro']):
            m.step(0)
        seeds={}
        blocked=False
        for row in R[1:]:
            f,n,rf=row['frame'],row['round'],row['round_frame']
            if f in starts:
                seeds[n]=deepcopy(rng.bit_generator.state)
                m.c.save(m.dir/f'R{n}.state')
                last_hit=-1000
            if f in votes and votes[f]['u'] is not None:
                assert abs(rng.random()-votes[f]['u'])<1e-12
            if rf and row['cpu']==5 and row['new_decision'] and row['action']=='reflect' and rf-last_hit<=180 and m.gap()>=125:
                if m.sample()[3] in (48,49,50,51,52,53,168,169,170):
                    m.c.save(m.dir/f'F{f}.state')
                    anchors.append((n,f,'far',last_hit))
            m.step(row['p1'])
            if not rf:
                blocked=False
                continue
            assert m.sample()[:7]==tuple(row[k] for k in 'hp opp_hp my_act opp_act gap combo meter'.split()),f
            if row['cpu']!=5:
                continue
            if rf>1 and row['hp']<R[f-1]['hp']:
                last_hit=rf
            now=contact(m)
            if now and not blocked:
                m.c.save(m.dir/f'F{f}.state')
                anchors.append((n,f,'block',last_hit))
            blocked=now
        print('original verified',len(R)-1,'frames',len(anchors),'anchors',flush=True)
        checks=[]
        for n,f,kind,last in anchors:
            m.c.load(m.dir/f'F{f}.state')
            # Independent one-position tests. Do not pool alternative histories.
            book.cover_counts.clear()
            d=GuardDriver(m,book)
            d.last_hit=last
            d.frames=R[f]['round_frame']-int(kind=='far')
            if kind=='block':
                from cover import zone
                d.trigger=dict(f=d.frames,act=R[f]['my_act'],gap=m.gap())
                d.arm(zone(m.gap()))
                d.previous_block=True
            gen=np.random.default_rng(SEED+f)
            start=f+int(kind=='block')
            count=min(90,next(g['end'] for g in gs if n==g['round'])-start+1)
            h0,p0=m.sample()[:2]
            t1=start+count-1
            first=''
            local=[]
            for j in range(count):
                key,done=advance(d,net,gen,local,n)
                if not j:
                    first=d.name
                if done:
                    break
            h,p=m.sample()[:2]
            checks.append(dict(game=n,global_frame=f,local_frame=R[f]['round_frame'],kind=kind,act=R[f]['my_act'],
                 old_loss=h0-R[t1]['hp'],new_loss=h0-h,old_damage=p0-R[t1]['opp_hp'],new_damage=p0-p,
                 new_first=first,old_elapsed=count,new_elapsed=j+1))
        write(out/'paired.csv',checks)
        print('anchor loss',[(x['global_frame'],x['old_loss'],x['new_loss'],x['new_first']) for x in checks if x['new_loss'] or x['old_loss']],flush=True)
        for label,driver in [('v03r',ReachDriver),('v03g',GuardDriver)]:
            book.cover_counts.clear()
            for g in gs:
                n=g['round']
                m.c.load(m.dir/f'R{n}.state')
                gen=np.random.default_rng()
                gen.bit_generator.state=deepcopy(seeds[n])
                d=driver(m,book)
                local=[]
                for t in range(8500):
                    key,done=advance(d,net,gen,local,n)
                    h,p,x,y,gap,q,stock,*_=m.sample()
                    if label=='v03r':
                        r=R[g['first']+t]
                        assert (key,h,p,x,y,gap,q,stock)==tuple(r[k] for k in 'p1 hp opp_hp my_act opp_act gap combo meter'.split()),(n,t,r['frame'])
                    traces.append(dict(version=label,game=n,f=t+1,pad=key,hp=h,opp_hp=p,act=x,opp_act=y,gap=gap,
                         action=d.name,guard=int(getattr(d,'cover',None) is not None),wait_joe=int(getattr(d,'wait_joe',False))))
                    if done:break
                assert done
                if label=='v03r':
                    assert (t+1,h,p)==(g['frames'],g['hp'],g['enemy_hp'])
                decisions.extend(dict(version=label,**c) for c in local)
                updates.extend(dict(game=n,**u) for u in getattr(d,'cover_log',[]))
                cover=[c for c in local if c['source']=='cover']
                item=dict(version=label,game=n,hp=h,opp_hp=p,frames=t+1,cover=len(cover),updates=getattr(d,'cover_count',0),
                          bayes_changed=sum(c['game']['shift']>1e-7 for c in cover),won=int(h>p))
                print(item,flush=True)
                totals.append(item)
        write(out/'rounds.csv',totals)
        write(out/'frames.csv',traces)
        for file,entries in [('decisions',decisions),('observations',updates)]:
            with (out/(file+'.jsonl')).open('x') as fh:
                for a in entries:
                    print(json.dumps(a),file=fh)


if __name__=='__main__':
    verify(*map(Path,sys.argv[1:]))
