"""Evaluate every observed decision on its own prefix, without leaking branch outcomes."""
from fixtures import *
from policy import Corner,keys,guard,abort,wall,CUES
import copy

def replay():
    path=V1/'fresh10_live'
    events=[]
    cases=ref.read(ROOT/'test/points.json')
    with lab() as c:
        for n,block in itertools.groupby(ref.rows(path/'frames.csv'),lambda row:int(row['round'])):
            tape=list(block)
            c.load(path/f'{169+n}.state')
            policy=Corner(29150+n)
            for j,row in enumerate(tape):
                d,i=fb.fighters(c.ram())
                if row['rule'] in CUES and wall(d,i):
                    # A shadow invocation looks only at prefix history. Do not advance its
                    # alternative jump/attack on an old path that never executed it.
                    policy.observe(d,i)
                    key=next(pt for pt in cases if pt['frame']==j+1 and pt['game']==n)
                    a,pol=policy.choose(key['ctx'])
                    policy.pending=(j+1,key['ctx'])
                    events.append((key,a,pol,tape[j:j+210]))
                policy.frame=j+1
                if policy.pending and policy.pending[0]!=j+1:policy.observe(d,i)
                c.step(int(row['daimon_pad']),int(row['iori_pad']))
    assert len(events)==len(cases)
    results=[]
    with lab() as c:
        for pt,name,pol,tape in events:
            file=ROOT/'test'/pt['case']
            assert ref.sha(file)==pt['sha']
            for variant in ['original','corner']:
                c.load(file)
                d,i=fb.fighters(c.ram())
                seq=keys(name,guard(i,d)&192)
                head=launch=grab=first=0
                active=variant=='corner'
                windows={}
                for t,row in enumerate(tape):
                    if active and (abort(i,t) or t>=14):active=False
                    y=(seq[t] if t<len(seq) else guard(i,d)) if active else int(row['iori_pad'])
                    c.step(int(row['daimon_pad']),y)
                    d,i=fb.fighters(c.ram())
                    if variant=='original':
                        assert (life(d),life(i),d.animation,i.animation)==tuple(int(row[k]) for k in ('daimon_hp','iori_hp','daimon_act','iori_act'))
                    if t<30:
                        if not first and d.animation>=80:first=d.animation
                        if life(i)<pt['ih'] and d.animation==209:
                            head=1
                            if 3<=i.animation<=19 or i.animation in (122,123,286,288):launch=1
                        if 400<=i.animation<500:grab=1
                    if t in (29,59,89,209) or not min(life(i),life(d)) or t==len(tape)-1:
                        for k in (30,60,90,210):
                            if k not in windows and (t+1>=k or not min(life(i),life(d)) or t==len(tape)-1):
                                windows[k]=(pt['dh']-life(d),pt['ih']-life(i))
                    if not min(life(i),life(d)):break
                v=dict(game=pt['game'],frame=pt['frame'],ctx=pt['ctx'],gap=pt['gap'],variant=variant,
                       move='backC' if variant=='original' else name,first=first,head30=head,air30=launch,grab30=grab,
                       horizon=t+1,weight=pol['weight'])
                for k,(dmg,hurt) in windows.items():
                    v[f'dealt{k}']=dmg;v[f'taken{k}']=hurt
                results.append(v)
    with (ROOT/'paired.csv').open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=results[0].keys());w.writeheader();w.writerows(results)
    for mode in ('original','corner'):
        data=[a for a in results if a['variant']==mode]
        print('PAIRED',mode,len(data),collections.Counter(r['move'] for r in data),{k:sum(r[k] for r in data) for k in ['head30','air30','grab30','dealt60','taken60']})
        for r in data:
            if r['game']==8 and r['frame']==2371:print('CASE',r)
if __name__=='__main__':replay()
