"""Compare the sampled C vote at each independent live anchor. No new campaign."""
import csv
import json
import sys
from pathlib import Path

import cv2
import torch
from check_punish import Match, ROOT, write
from strategy import INDEX, guard, load
from reach_c import ReachDriver
from seal_wake import enable, SealDriver
from single_live import panel


def probe(m,book,variant,row,out,events):
    f=int(row['frame'])
    h0,p0,x0,y0,gap,_,stock,*_=m.sample()
    d=variant(m,book)
    d.observe()
    key=d.choose(INDEX[row['action']])
    option=d.current
    hits=[]
    prev=p0
    for t in range(120):
        done=d.tick(key)
        h,p,x,y,g,q,b,*_=m.sample()
        events.append(dict(vote=f,variant=variant.__name__,offset=t,key=key,act=x,opp_act=y,
                           hp=h,opp_hp=p,gap=g,meter=b,combo=q))
        if p<prev:
            hits.append([t+1,x,q,prev-p])
            if (variant==ReachDriver and f in (3444,9030,11520,25966) and
                    ((x==212 and q==2) or (x==178 and q==3) or (x==158 and q==4))):
                img=panel.render(m.c,int(row['stage']),int(row['cpu']),(0,0),
                        h,p,b,d.name,(),q,q,int(stock>b),'同局分岔  /  不計戰績',0,0)
                img[:48,:960]=panel.patch(960,48,f'神樂 vs. {panel.enemy(int(row["cpu"]))}   /   F{f} 分岔   +{t}F')
                img[:65,974:1280]=panel.patch(306,65,'CHIZURU   /   v0.3+R')
                desc=('近站 C' if hits[0][1]==98 else '下 C')+' → 前 A'
                if x==178:
                    desc+=' → 零技'
                elif x==158:
                    desc='祝詞 → 天瑞'
                img[272:522,975:1275]=0
                img[281:333,975:1275]=panel.patch(300,52,desc)
                img[368:418,975:1275]=panel.patch(300,50,f'累計傷害   {p0-p} HP')
                img[600:647,975:1275]=panel.patch(300,47,'原局面  /  改起手測試')
                assert cv2.imwrite(str(out/f'vote-{f}-hit-{q}.png'),img)
        prev=p
        if done:
            break
        key=d.poll() if d.current or d.follow else None
        if key is None:
            key=guard(m)
        if 'throw_became_close_c' in d.events and d.current is not None:
            option=d.current
    return dict(frame=f,stage=row['stage'],cpu=row['cpu'],vote=row['action'],variant=variant.__name__,
                gap=gap,opponent=y0,meter=stock,route=getattr(option,'route',row['action']),
                six_a=int(len(hits)>1 and hits[1][1:3]==[212,2]),
                three=int(len(hits)>2 and hits[2][2]==3),damage=p0-p,taken=h0-h,hits=json.dumps(hits))


def run(src,out,stop):
    torch.set_num_threads(1)
    _,book=load(ROOT/'runs/v03')
    enable(book)
    meta=json.loads((src/'manifest.json').read_bytes())
    out.mkdir(exist_ok=False)
    records=[]
    events=[]
    with Match(True) as m,(src/'frames.csv').open() as f:
        m.me,m.them,m.side=0x8100,0x8300,0
        for _ in range(meta['intro']):
            m.step(0)
        pivot=m.dir/'pre.state'
        for row in csv.DictReader(f):
            frame=int(row['frame'])
            if frame>stop:
                break
            if row['new_decision']=='1' and row['action'] in ('poke','quick','throw') and row['punish_169']=='0':
                d=ReachDriver(m,book)
                d.observe()
                d.choose(INDEX[row['action']])
                if d.c_starter or row['action']=='throw':
                    m.c.save(pivot)
                    for variant in (SealDriver,ReachDriver):
                        records.append(probe(m,book,variant,row,out,events))
                        m.c.load(pivot)
            m.step(int(row['p1']))
            if int(row['round_frame']):
                assert m.sample()[:7]==tuple(int(row[k]) for k in
                      'hp opp_hp my_act opp_act gap combo meter'.split()),frame
    write(out/'branches.csv',records)
    write(out/'inputs.csv',events)
    print('anchors',len(records)//2)
    for name in ('SealDriver','ReachDriver'):
        print(name,{k:sum(r[k] for r in records if r['variant']==name)
                    for k in ('six_a','three','damage','taken')})


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]))
