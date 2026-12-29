"""Fixed P1 tape, fresh branch for every wall event; restore V1 detector on each historical prefix."""
from fixtures import *
from policy import Corner,CUES
import copy

def replay():
    path=V1/'fresh10_live'
    points={(r['game'],r['frame']):r for r in ref.read(ROOT/'test/points.json')}
    result=[]
    for n,block in itertools.groupby(ref.rows(path/'frames.csv'),lambda x:int(x['round'])):
        rows=list(block)
        if not any(x[0]==n for x in points):continue
        state=Corner(29150+n)
        old=GroundGuard()
        with lab() as c:
            c.load(path/f'{169+n}.state')
            for j,r in enumerate(rows):
                d,i=fb.fighters(c.ram())
                state.__dict__.update(old.__dict__)
                pt=points.get((n,j+1))
                if pt:
                    clone=copy.deepcopy(state)
                    assert state.pending is None and state.probe is None and state.play is None
                    x=pt['case']
                    assert ref.sha(ROOT/'test'/x)==pt['sha']
                    for arm in ('v1','v2'):
                        c.load(ROOT/'test'/x)
                        q,z=fb.fighters(c.ram())
                        assert d==q and i==z
                        fired=False;head=air=thrown=0
                        acts=[];trace=[]
                        temp=dict(game=n,frame=j+1,gap=pt['gap'],ctx=pt['ctx'],variant=arm)
                        for t,v in enumerate(rows[j:j+210]):
                            y=int(v['iori_pad'])
                            if arm=='v2' and (t==0 or clone.probe or clone.play):
                                y=clone.process(q,z,int(v['original_pad']))
                                if clone.note.startswith('wall_') and clone.note!='wall_follow':acts.append(clone.note)
                            c.step(int(v['daimon_pad']),y)
                            prev=life(z)
                            q,z=fb.fighters(c.ram())
                            if arm=='v1':
                                assert (life(q),life(z),q.animation,z.animation)==tuple(int(v[k]) for k in ['daimon_hp','iori_hp','daimon_act','iori_act'])
                            if t<30:
                                if prev>life(z) and q.animation==209:
                                    head=1
                                    if 3<=z.animation<=19 or z.animation in (122,123,286,288):air=1
                                thrown=max(thrown,int(400<=z.animation<500))
                            trace.append((t+1,y,q.animation,z.animation,life(q),life(z)))
                            if min(life(q),life(z))==0:break
                        temp.update(move='backC' if arm=='v1' else '+'.join(acts),head30=head,air30=air,grab30=thrown,horizon=len(trace))
                        for k in (30,60,90,210):
                            end=trace[min(k,len(trace))-1]
                            temp[f'dealt{k}']=pt['dh']-end[-2];temp[f'taken{k}']=pt['ih']-end[-1]
                        result.append(temp)
                        if (n,j+1)==(8,2371):
                            with (ROOT/f'F2371_{arm}.csv').open('x',newline='') as f:
                                w=csv.writer(f);w.writerow('delta pad daimon_act iori_act daimon_hp iori_hp'.split());w.writerows(trace)
                    c.load(ROOT/'test'/x)
                state.process(d,i,int(r['original_pad']))
                y=old.process(d,i,int(r['original_pad']))
                assert (y,old.note)==(int(r['iori_pad']),r['rule'])
                c.step(int(r['daimon_pad']),y)
    assert len(result)==2*len(points)
    with (ROOT/'comparison.csv').open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=result[0].keys());w.writeheader();w.writerows(result)
    for mode in ('v1','v2'):
        a=[v for v in result if v['variant']==mode]
        print('CHECK',mode,len(a),collections.Counter(v['move'] for v in a),{k:sum(v[k] for v in a) for k in ['head30','air30','grab30','dealt60','taken60']})
        print(next(r for r in a if r['game']==8 and r['frame']==2371))
if __name__=='__main__':replay()
