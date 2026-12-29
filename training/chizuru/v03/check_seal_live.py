"""Reproduce the prior Kim clip from recorded inputs and let the next vote play."""
from pathlib import Path
import csv
import copy
import json
import sys

import cv2
import numpy as np
import torch
from single_live import Driver, Match, MODEL, load, pick, panel
from tenzui import TenzuiDriver
from seal_wake import SealDriver, enable
from check_punish import write


def run(m,net,old,rng,cls,frame,out):
    d=cls(m,old.book)
    for name in ('memory','history','events','current','ctx','last_game','name','frames','last_choice','wake'):
        setattr(d,name,copy.deepcopy(getattr(old,name)))
    rng=copy.deepcopy(rng)
    votes=[]
    trace=[]
    # Give both policies the same 74 frames from the third decision, even
    # when the previous controller's action ends earlier.
    for f in range(frame,18774):
        d.events.clear()
        k=d.poll()
        if k is None:
            k,top,c=pick(d,net,rng)
            votes.append(dict(driver=cls.__name__,frame=f,action=c['action'],table=c['game'].get('table',''),
                              w=c['game'].get('clock',0),prob=c['prob'],u=c['u'],top=json.dumps(top)))
        done=d.tick(k)
        h,p,x,y,g,q,b,*_=m.sample()
        trace.append(dict(frame=f,key=k,action=d.name,hp=h,life=p,x=x,y=y,gap=g,combo=q,meter=b,
                          events='|'.join(d.events)))
        if cls==SealDriver and f in (18702,18755):
            img=panel.render(m.c,0,18,(0,0),h,p,b,d.name,top,q,4,1,'重播分岔  /  不計入原戰績',0,0)
            img[:48,:960]=panel.patch(960,48,f'神樂千鶴   vs.   金卡法    /    零技命中後    •    F{f}')
            for y0,height,msg in [(6,46,'CHIZURU   /   v0.3+S'),(272,42,'零技倒地  /  起身選擇'),
                                  (597,50,'前兩波   34 + 29 HP')]:
                img[y0:y0+height,975:1275]=panel.patch(300,height,msg)
            assert cv2.imwrite(str(out/f'F{f}.png'),img)
        if done:
            break
    assert len(votes)>=3 and f==18773
    assert [(v['frame'],v['action']) for v in votes[:2]]==[(18370,'poke'),(18509,'wake_low_seal')]
    assert votes[2]['frame']==18700
    assert (trace[329]['hp'],trace[329]['life'])==(77,29)
    for v in votes:
        print(v['driver'],v['frame'],v['action'],v['table'],v['w'])
    print('final',f,h,p)
    write(out/f'{cls.__name__}.csv',trace)
    return votes,trace


def main(src,out):
    torch.set_num_threads(1)
    out.mkdir(exist_ok=False)
    meta=json.loads((src/'manifest.json').read_bytes())
    net,book=load(MODEL)
    enable(book)
    rng=np.random.default_rng(meta['seed'])
    with Match(True) as m,(src/'frames.csv').open() as stream:
        m.me,m.them,m.side=0x8100,0x8300,0
        for _ in range(meta['intro']):
            m.step(0)
        for f,r in enumerate(csv.DictReader(stream),1):
            assert f==int(r['frame']) and int(r['p2'])==0
            if f==18370:
                break
            if not int(r['round_frame']):
                m.step(int(r['p1']))
                continue
            if int(r['round_frame'])==1:
                old=Driver(m,book)
            old.events.clear()
            k=old.poll()
            if k is None:
                k,_,_=pick(old,net,rng)
            assert k==int(r['p1'])
            old.tick(k)
            assert tuple(m.sample()[:7])==tuple(int(r[k]) for k in
                    'hp opp_hp my_act opp_act gap combo meter'.split())
        st=m.dir/'kim.state'
        m.c.save(st)
        v0,t0=run(m,net,old,rng,TenzuiDriver,f,out)
        m.c.load(st)
        v1,t1=run(m,net,old,rng,SealDriver,f,out)
        assert [a['key'] for a in t0[:330]]==[a['key'] for a in t1[:330]]
        assert v0[2]['u']==v1[2]['u'] and v1[2]['table']=='seal-0-0'
        write(out/'votes.csv',v0+v1)


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
