"""Check same-state Iori windows and separately run closed-loop from each actual start."""
import json,sys,csv
from contextlib import closing
from pathlib import Path
from collections import Counter
from iori_windows import POINTS
from review_guard import Match,inputs
from iori_defense import IoriDefense
from team import Worker,AfterGuard,ready

def check(m,src,states,out):
    meta,games,rows=inputs(src)
    if Path(json.loads((states/'origin.json').read_bytes())['path'])!=src.resolve():
        raise ValueError('Wrong source replay')
    m.side,m.me,m.them=0,0x8100,0x8300
    for _ in range(meta['intro']):m.step(0)
    return games,rows

def play(src,states,out):
    out.mkdir(parents=True)
    with Match(True) as m,closing(Worker(out,27)) as w,(out/'closed.csv').open('x',encoding='utf8',newline='') as stream:
        assert w.read(5)==b'READY'
        games,rows=check(m,src,states,out)
        writer=csv.writer(stream)
        writer.writerow('round f key hp q x y d combo stocks action'.split())
        scores=[]
        for n in POINTS:
            g=games[n-1]
            m.c.load(states/f'{n}_1.state')
            assert ready(m) and m.r[0x8370]==g['cpu'] and tuple(g['start_hp'])==m.sample()[:2]
            guard=AfterGuard(27)
            diff=None
            for f in range(1,5600):
                force=guard.next(m,f)
                pad,label=w.key(m,n if f==1 else 0,force)
                if force is not None:
                    assert pad==force
                    label=guard.label
                m.step(pad)
                h,q,x,y,d,c,s,*_=m.sample()
                writer.writerow([n,f,pad,h,q,x,y,d,c,s,label])
                if diff is None and (f>g['frames'] or pad!=rows[g['first']+f-1]['p1']):diff=f
                if diff is None:
                    ref=rows[g['first']+f-1]
                    assert [h,q,x,y,d,c,s]==[ref[k] for k in ('hp','opp_hp','my_act','opp_act','gap','combo','meter')]
                if not min(h,q) or m.r[0xa83a]==m.r[0xa83b]==0:break
            else:raise AssertionError('no result')
            z=dict(round=n,first_diff=diff,frames=f,hp=h,opp_hp=q,original=[g['hp'],g['enemy_hp']])
            print(z,flush=True)
            scores.append(z)
        (out/'closed.json').write_text(json.dumps(scores,indent=2),encoding='utf8')

def probe(src,states,out):
    # Counterfactuals use recorded input until first intervention and then the
    # same recorded input stream outside this defense layer. No future lookup
    # by the decision maker. Compare damage only within the original window.
    out.mkdir(parents=True)
    with Match(False) as m,(out/'forks.csv').open('x',encoding='utf8',newline='') as stream:
        games,rows=check(m,src,states,out)
        writer=csv.writer(stream)
        writer.writerow('round start end reason first_change rules original_loss new_loss original_damage new_damage old_grab new_grab old_tech new_tech'.split())
        for n,pts in POINTS.items():
            g=games[n-1]
            for f,duration,name in pts:
                start=g['first']+f-1
                end=min(g['end'],start+duration-1)
                sample=rows[start:end+1]
                pre=rows[start-1]
                m.c.load(states/f'{n}_{f}.state')
                assert (pre['hp'],pre['opp_hp'],pre['my_act'],pre['opp_act'],pre['gap'])==m.sample()[:5]
                for z in sample:
                    m.step(z['p1'])
                    assert (z['hp'],z['opp_hp'],z['my_act'],z['opp_act'],z['gap'])==m.sample()[:5]
                m.c.load(states/f'{n}_{f}.state')
                active=IoriDefense()
                hist=rows[start-2]
                active.last=(hist['my_act'],hist['opp_act'],hist['gap'])
                active.inputs.extend(k['p1'] for k in rows[start-8:start])
                changes=[]
                rules=[]
                acts=[]
                for z in sample:
                    pad,tag=active.next(m.r,z['p1'])
                    if tag and (not rules or rules[-1]!=tag):rules.append(tag)
                    if z['p1']!=pad:changes.append(z['round_frame'])
                    m.step(pad)
                    h,q,x,y,*_=m.sample()
                    acts.append(x)
                    if min(h,q)==0:break
                original=[z['my_act'] for z in sample]
                rec=[n,f,rows[end]['round_frame'],name,changes[0] if changes else '-',','.join(rules),
                    pre['hp']-rows[end]['hp'],pre['hp']-h,pre['opp_hp']-rows[end]['opp_hp'],pre['opp_hp']-q,
                    int(max(original)>=400),int(max(acts)>=400),int(76 in original),int(76 in acts)]
                writer.writerow(rec)
                print(*rec)

if __name__=='__main__':
    {'play':play,'probe':probe}[sys.argv[1]](*map(Path,sys.argv[2:]))
