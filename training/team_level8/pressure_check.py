"""Offline same-opening and local intervention tests, Team Iori. No live hooks."""
import argparse, copy, csv, json
from pathlib import Path
from itertools import groupby
from review_guard import inputs,measure,Match,word,signed
from lab import hp,mask,flip
from check_height import write

ROUNDS=(2,6,11)
def capture(src,out):
    meta,games,rows=inputs(src)
    out.mkdir(exist_ok=False,parents=True)
    data=[]
    with Match(False) as m:
        m.side,m.me,m.them=0,0x8100,0x8300
        for _ in range(meta['intro']):m.step(0)
        for j,z in enumerate(rows[1:games[10]['end']+1],1):
            f,n=z['round_frame'],z['round']
            keep=f and n in ROUNDS
            if keep and f==1:
                m.c.save(out/f'r{n:02}-start.state')
            m.step(z['p1'])
            if f:
                assert m.sample()[:7]==tuple(z[k] for k in ('hp','opp_hp','my_act','opp_act','gap','combo','meter')),j
            if keep:
                touch,hits,p,q=measure(m)
                data.append(dict(**z,contact=int(touch),taken=hits,dx=q['x']-p['x'],height=p['y']-q['y'],
                                 stop=p['stop'],foe_stop=q['stop'],flag=p['flag'],enemy_flag=q['flag'],
                                 rc=p['rc'],foe_rc=q['rc'],px=p['x'],qx=q['x'],form=m.r[0x84d7]))
    write(out/'observed.csv',data)
    (out/'audit.json').write_text(json.dumps(dict(src=str(src.resolve()),checked=games[10]['end'],
                                   cases=len(data)),indent=2),encoding='utf8')

def play(src,out,runs):
    from contextlib import closing
    from team import Worker,AfterGuard,ready
    meta,games,rows=inputs(src)
    states=out/'original'
    assert Path(json.loads((states/'audit.json').read_bytes())['src'])==src
    runs.mkdir(parents=True)
    history=[]
    with Match(True) as m,closing(Worker(runs,27)) as w:
        assert w.read(5)==b'READY'
        m.side,m.me,m.them=0,0x8100,0x8300
        for _ in range(meta['intro']):m.step(0)
        for n in ROUNDS:
            g=games[n-1]
            m.c.load(states/f'r{n:02}-start.state')
            assert ready(m) and tuple(g['start_hp'])==m.sample()[:2]
            guard=AfterGuard(27)
            diff=None
            steps=[]
            for f in range(1,5601):
                force=guard.next(m,f)
                pad,name=w.key(m,n if f==1 else 0,force)
                if force is not None:
                    assert force==pad
                    name=guard.label
                m.step(pad)
                h,q,x,y,d,c,s=m.sample()[:7]
                if diff is None:
                    z=rows[g['first']+f-1]
                    if f>g['frames'] or z['p1']!=pad:diff=f
                    else:assert (h,q,x,y,d,c,s)==tuple(z[k] for k in ('hp','opp_hp','my_act','opp_act','gap','combo','meter'))
                steps.append(dict(round_frame=f,p1=pad,my_act=x,opp_act=y,hp=h,opp_hp=q,gap=d,action=name,contact=int(measure(m)[0])))
                if not min(h,q) or m.r[0xa83a]==m.r[0xa83b]==0:break
            else:raise ValueError('unfinished')
            write(runs/f'r{n:02}.csv',steps)
            record=dict(round=n,cpu=g['enemy'],first_diff=diff,frames=f,start_hp=g['start_hp'][0],
                        original_hp=g['hp'],original_enemy=g['enemy_hp'],hp=h,enemy=q,margin_gain=h-q-g['hp']+g['enemy_hp'])
            history.append(record)
            print(record,flush=True)
    write(runs/'closed.csv',history)

# Fixed diagnostic windows include startup and the entire original damage string.
WINDOWS={
    2:[(1,38),(966,1150),(1860,1938),(2329,2515)],
    6:[(768,907),(1207,1363),(1532,1669),(2176,2339),(2438,2496),(2640,2811),
       (3680,3726),(4020,4070),(4190,4250)],
    11:[(316,456),(802,845),(1223,1347),(1581,1621),(1764,1830),(2198,2230),
        (2350,2414),(2760,2806),(2934,2984),(3076,3126),(3227,3280),(3468,3558)]}

def forks(src,out,runs):
    from iori_defense import IoriDefense
    meta,games,rows=inputs(src)
    states=out/'original'
    assert Path(json.loads((states/'audit.json').read_bytes())['src'])==src
    runs.mkdir(exist_ok=True,parents=True)
    history=[]
    with Match(False) as m:
        m.side,m.me,m.them=0,0x8100,0x8300
        for _ in range(meta['intro']):m.step(0)
        snap=m.dir/'local.state'
        for n in ROUNDS:
            g=games[n-1]
            m.c.load(states/f'r{n:02}-start.state')
            windows=dict(WINDOWS[n])
            stop=max(windows.values())
            for f in range(1,stop+1):
                z=rows[g['first']+f-1]
                if f in windows:
                    start=m.sample()
                    m.c.save(snap)
                    record=dict(round=n,begin=f,end=windows[f],start_hp=start[0],start_opp=start[1])
                    for kind in ('old','fixed'):
                        m.c.load(snap)
                        new=IoriDefense()
                        changes=[]
                        tags=[]
                        last=False
                        contacts=[]
                        hurt=[]
                        taken=[]
                        h,q=start[:2]
                        for i in range(f,windows[f]+1):
                            orig=rows[g['first']+i-1]
                            k=orig['p1']
                            if kind=='fixed':
                                locked=orig['action'].startswith(('防後確反','續守','防破防'))
                                k,tag=new.next(m.r,k,k if locked else None)
                                # Original inputs already include HeightGuard.
                                # Isolate the new pressure rules in local forks.
                                if k!=orig['p1']:
                                    changes.append(i)
                                    if tag not in tags:tags.append(tag)
                            m.step(k)
                            if kind=='old':
                                assert m.sample()[:7]==tuple(orig[k] for k in ('hp','opp_hp','my_act','opp_act','gap','combo','meter'))
                            block=measure(m)[0]
                            if block and not last:contacts.append(i)
                            last=block
                            h1,q1=m.sample()[:2]
                            if h1<h:hurt.append(i)
                            if q1<q:taken.append(i)
                            h,q=h1,q1
                            if not min(h,q) or m.r[0xa83b]==m.r[0xa83a]==0:break
                        record[kind+'_loss']=start[0]-h
                        record[kind+'_hit']=start[1]-q
                        record[kind+'_guard']=' '.join(map(str,contacts))
                        record[kind+'_hurt']=' '.join(map(str,hurt))
                    record.update(diff=changes[0] if changes else '',tags=' '.join(tags))
                    history.append(record)
                    m.c.load(snap)
                m.step(z['p1'])
                assert m.sample()[:5]==tuple(z[k] for k in ('hp','opp_hp','my_act','opp_act','gap'))
    write(runs/'forks.csv',history)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('job')
    p.add_argument('source',type=Path)
    p.add_argument('dest',type=Path)
    p.add_argument('name',nargs='?',default='verification')
    args=p.parse_args()
    src,out=args.source.resolve(),args.dest.resolve()
    if args.job=='capture':capture(src,out/'original')
    elif args.job=='play':play(src,out,out/args.name)
    elif args.job=='forks':forks(src,out,out/args.name)
    else:raise ValueError(args.job)
if __name__=='__main__':main()
