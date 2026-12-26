"""One row per identical human prefix. Report distance at first different input, not takeover."""
from humanstats21 import read,save,nsum,count,B,R
from collections import defaultdict,Counter
import gzip,csv,json
def key(r):return (r['round'],r['kind'],r['point'])
def paths(root):
    out=defaultdict(list)
    with gzip.open(root/'human/branches.csv.gz','rt') as f:
        for row in csv.DictReader(f):out[key(row)].append(row)
    return out
def act(z):
    if int(z['new_grab']):return 'grab'
    if int(z['new_miss']):return 'miss'
    return 'none'
def main():
    prev=B.parent/'v20'
    old,new=[read(base/'results/human_points.csv') for base in [prev,B]]
    assert len(old)==len(new)==242
    a,b=paths(prev),paths(B)
    assert len(a)==len(b)==242
    cache={}
    rows=[]
    for x,y in zip(old,new):
        assert key(x)==key(y) and x['sha']==y['sha'] and x['seed']==y['seed']
        i,t,j=key(x)
        if i not in cache:
            cache[i]=read(B.parent/'v19/human/20261227-020615'/f'round-{int(i):02d}.csv')
        h=cache[i][int(y['start'])-2]
        ref=a[key(x)];cand=b[key(y)]
        d=dict(round=i,kind=t,point=j,start=y['start'],gap_start=y['gap'],old_act=y['act'],v20=act(x),v21=act(y),diff_frame=0,diff_gap='',kyo_act='',daimon_act='',v20_action='',v21_action='',v20_button='',v21_button='')
        for n,(u,v) in enumerate(zip(ref,cand)):
            assert u['kyo_pad']==v['kyo_pad'] and u['frame']==v['frame']
            if u['daimon_pad']!=v['daimon_pad']:
                d.update(diff_frame=u['frame'],diff_gap=abs(int(h['kyo_x'])-int(h['daimon_x'])),kyo_act=h['kyo_act'],daimon_act=h['daimon_act'],
                         v20_action=u['action'],v21_action=v['action'],v20_button=u['daimon_pad'],v21_button=v['daimon_pad'])
                break
            assert all(u[f]==v[f] for f in ('kyo_hp','daimon_hp','kyo_act','daimon_act','kyo_x','daimon_x'))
            h=v
        h=cache[i][int(y['start'])-2]
        for v in cand:
            if 'skip20:' in v['events'] or 'stop20:' in v['events']:
                assert abs(int(h['kyo_x'])-int(h['daimon_x']))>=87
            h=v
        for r,v in zip((x,y),('v20','v21')):
            for k in ('loss6','loss16','loss30','dealt30','jab_stuffed','grab','miss'):
                d[v+'_'+k]=r['new_'+k]
            for k in ('act51','cross_after_ab','punish','punish_damage'):d[v+'_'+k]=r[k]
        for k in ('loss6','loss16','loss30','dealt30','jab_stuffed','grab','miss'):d['v19_'+k]=y['old_'+k]
        rows.append(d)
    save(R/'human_comparison.csv',rows)
    tw=[d for d in rows if d['kind']=='throw' and d['v20']!=d['v21']]
    save(R/'throw_changes.csv',tw)
    print('changed throw outcomes',Counter((d['v20'],d['v21']) for d in tw))
    for d in tw:
        if 'grab' in (d['v20'],d['v21']):print({k:d[k] for k in ['round','point','diff_frame','diff_gap','kyo_act','daimon_act','v20','v21','v20_action','v21_action']})
    print('new misses',[(r['diff_frame'],r['diff_gap'],r['kyo_act']) for r in tw if r['v21']=='miss'])
    ks=[x for x in rows if x['kind']=='6B']
    assert all(z['v20_loss6']==z['v21_loss6'] for z in ks)
    print('6B same loss',len(ks),'jab differences',sum(int(z['diff_frame'])!=0 for z in rows if z['kind']=='jab'))
if __name__=='__main__':main()
