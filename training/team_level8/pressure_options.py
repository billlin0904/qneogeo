"""Same-state candidate screen. Replay timings are confined to this offline test."""
import csv,sys
from pathlib import Path
from pressure_check import ROUNDS, inputs, Match, write, measure, mask, flip
from lab import hp

def seq(name):
    if name=='236A':return [mask(c) for c in ('2','3','6A','6A')]
    if name=='623C':return [mask(c) for c in ('6','2','3C','3C')]
    if name=='hopC':return [16,16]+[0]*9+[2]*3
    if name=='backD':return [80]*2+[0]*7+[512]*3
    if name=='8D':return [16]*5+[0]*8+[512]*3
    if name=='roll':return [mask('6AB')]*3
    if name in ('1','4'):return [mask(name)]*28
    return [mask(name)]*5

def run(src,out,folder):
    meta,games,rows=inputs(src)
    data=[]
    with Match(False) as m:
        m.side,m.me,m.them=0,0x8100,0x8300
        for _ in range(meta['intro']):m.step(0)
        for n,points in {2:(6,995,997,999,1002,1878,2362,2367),
                         6:(793,798,800,1221,1225,1562,2199,2460,2670,3694,4036,4206,4209),
                         11:(339,343,1232,1590,1780,2369,2372,2779,2948,3091,3241,3487)}.items():
            game=games[n-1]
            m.c.load(folder/f'r{n:02}-start.state')
            snap=m.dir/'point.state'
            for f in range(1,max(points)+1):
                j=game['first']+f-1
                if f in points:
                    m.c.save(snap)
                    start=m.sample()[:5]
                    moves=('4C','6C','4D','6D','4A','4B','4AB') if start[2] in (424,425) else (
                        '1','4','2A','2B','C','6C','5D','2C','623C','hopC','backD','8D','roll')
                    for name in ('old',*moves):
                        m.c.load(snap)
                        facing=m.face()
                        s=seq(name) if name!='old' else []
                        acts=set()
                        contacts=0
                        last=measure(m)[0]
                        first=0
                        for t in range(100 if n!=2 else 120):
                            if name=='old':
                                if j+t>game['end']:break
                                pad=rows[j+t]['p1']
                            elif t<len(s):pad=s[t] if facing else flip(s[t])
                            else:pad=96 if m.face() else 160
                            m.step(pad)
                            h,q,x,y,d=m.sample()[:5]
                            if x>=80:acts.add(x)
                            hit=measure(m)[0]
                            if hit and not last:contacts+=1
                            last=hit
                            if not first and (h,q)!=start[:2]:first=f+t
                            if not min(h,q) or m.r[0xa83b]==m.r[0xa83a]==0:break
                        data.append(dict(n=n,f=f,me=start[2],enemy=start[3],gap=start[4],name=name,
                                         loss=start[0]-h,hit=start[1]-q,guard=contacts,first=first,
                                         last_x=x,last_y=y,acts=' '.join(map(str,sorted(acts)))))
                    m.c.load(snap)
                m.step(rows[j]['p1'])
                assert m.sample()[:5]==tuple(rows[j][k] for k in ('hp','opp_hp','my_act','opp_act','gap'))
    write(out/'probe.csv',data)

if __name__=='__main__':
    src,out=map(Path,sys.argv[1:3])
    run(src,out,out/'original')
