"""Score only complete FBNeo trajectories. Never fit on the held-out families."""
from common import *
from collections import Counter,defaultdict
import numpy as np
import terminals as farm
import stats_v3 as st
from lock import verify
ARMS=('normal','ab')

def lookup(branch,seed,scores):
    if branch['terminal'] is not None:
        result=dict(frame=-1,reason='local_terminal',hp=branch['hp'],score=branch['terminal'],input_sha256='')
        assert not branch['handoff'] and branch['reason']=='terminal'
    else:
        result=scores[branch['handoff'],seed]
        assert result['reason'] in ('KO','TIME') and len(result['input_sha256'])==64
    a,b=result['hp']
    assert result['score']==float(a>b)+.5*int(a==b)
    return result

def results(group,jobs):
    scores={}
    for name,seeds in jobs.items():
        doc=read(farm.respath(group,name))
        assert sorted(map(int,doc['scores']))==seeds
        for seed in seeds:
            k=(name.split('_')[0],seed)
            assert k not in scores
            scores[k]=doc['scores'][str(seed)]
    return scores

def policy(arm):
    p=read(ROOT/arm/'policy.json')
    assert tuple(p['options'])==options(arm) and tuple(p['columns'])==COLS[:8]
    assert p['training']==digest(ROOT/'training.json') and p['protocol']==digest(ROOT/'seal.json')
    return p

def evaluate(arm,kind):
    verify()
    sub=ROOT/arm
    sample=panel(kind)
    opts=('reference',)+options(arm)
    families=[x['family'] for x in sample]
    ix={x['hit_ram']:i for i,x in enumerate(sample)}
    assert len(sample)==len(set(families))==len(ix)
    cube=np.full((len(sample),len(opts),10),np.nan)
    rows=load(arm,kind)
    scores=results('matrix',farm.matrix_jobs(arm,kind))
    detail=[]
    for z in rows:
        i,j,k=ix[z['hit_ram']],opts.index(z['mode']),COLS.index(z['reply'])
        assert np.isnan(cube[i,j,k]) and z['family']==families[i]
        rr=[lookup(z,seed,scores) for seed in range(1,9)]
        cube[i,j,k]=np.mean([run['score'] for run in rr])
        for seed,run in enumerate(rr,1):
            detail.append(dict(family=families[i],hit_ram=z['hit_ram'],mode=z['mode'],reply=z['reply'],
                seed=seed,handoff=z['handoff'],source=z['source'],**run))
    assert np.isfinite(cube).all() and len(detail)==cube.size*8
    put(sub/(kind+'_scores.csv'),detail)
    mat=cube.mean(0)
    put(sub/(kind+'_matrix.csv'),[dict(action=m,**dict(zip(COLS,line))) for m,line in zip(opts,mat)])
    if kind=='dev':
        M=mat[1:,:8]
        w=st.solve(M)
        assert np.isclose(w.sum(),1) and min(w)>=0
        ph=emit(sub/'policy.json',dict(options=opts[1:],columns=COLS[:8],weights=w.tolist(),
             matrix=M.tolist(),training=digest(ROOT/'training.json'),protocol=digest(ROOT/'seal.json')))
        print(arm,'policy',ph,w,'floor',min(w@M),flush=True)
        test=None
    else:
        assert kind=='blind'
        test=np.array(policy(arm)['weights'])
    out=st.stage2(cube[:,1:],cube[:,0],families,weights=test)
    out['policy_sha256']=digest(sub/'policy.json')
    out['terminals']=dict(Counter(x['reason'] for x in detail))
    emit(sub/(kind+'_gate.json'),out)
    put(sub/(kind+'_families.csv'),[dict(family=row['family'],**{k:row[k]['floor'] for k in 'ABC'},
        **{k:row[k] for k in ('C-A','C-B')},weights=row['weights']) for row in out['per_family']])
    print(arm,kind,out['passed'],out['terminals'],flush=True)

def pairs(arm,n):
    verify()
    sub=ROOT/arm
    opts=options(arm)
    p=policy(arm)
    ix={x['hit_ram']:j for j,x in enumerate(panel('blind'))}
    chosen={(ix[x['hit_ram']],opts.index(x['mode']),COLS.index(x['reply'])):x for x in load(arm,'blind')
            if x['mode'] in opts and x['reply'] in COLS[:8]}
    obs=np.empty((16,len(opts),8),object)
    assert len(chosen)==obs.size
    for idx,z in chosen.items():obs[idx]=z['observed']
    seed=st.NORMAL_SEED if arm=='normal' else st.AB_SEED
    rows,audit=st.plan(p['matrix'],p['weights'],obs,seed)
    sh=emit(sub/'schedule.json',rows)
    req=defaultdict(set)
    def branch(pair,who):return chosen[pair['state'],pair[who],pair['reply']]
    local=0
    for pair in rows:
        for who in ('dynamic','static'):
            z=branch(pair,who)
            if z['handoff']:req[z['handoff']].add(pair['seed'])
            else:local+=1
    jobs={h+'_'+str(i):sorted(ss)[i:i+12] for h,ss in req.items() for i in range(0,len(ss),12)}
    unique=sum(map(len,req.values()))
    audit.update(terminal_at_branch=local,unique_handoff_seed_pairs=unique,cached_duplicate_arms=6000-local-unique,
        policy_sha=digest(sub/'policy.json'),schedule_sha=sh,master_seed=seed,
        same_action_pairs=sum(z['dynamic']==z['static'] for z in rows),
        mean_lambda=float(np.mean([z['lam'] for z in rows])),
        observed_correct=sum(z['obs']==z['reply'] for z in rows),unknown=sum(z['obs']==8 for z in rows))
    emit(sub/'stage3_audit.json',audit)
    put(sub/'confusion.csv',[dict(reply=k,**{x:sum(z['reply']==i and z['obs']==j for z in rows)
         for j,x in enumerate(st.LABELS)}) for i,k in enumerate(COLS[:8])])
    group='dynamic_'+arm
    farm.score(group,jobs,n,group)
    scores=results(group,jobs)
    for pair in rows:
        for who in ('dynamic','static'):
            z=branch(pair,who)
            rec=lookup(z,pair['seed'],scores)
            pair['family']=z['family']
            pair[who+'_mode']=z['mode']
            pair[who+'_handoff']=z['handoff']
            for k in ('score','hp','frame','reason','input_sha256'):pair[who+'_'+k]=rec[k]
        pair['observed_label']=st.LABELS[pair['obs']]
        pair['script']=COLS[pair['reply']]
        pair['delta']=pair['dynamic_score']-pair['static_score']
        if pair['dynamic']==pair['static']:assert pair['delta']==0
    put(sub/'stage3_pairs.csv',rows)
    result=st.stage3(*[np.reshape([p[k+'_score'] for p in rows],(30,100)) for k in ('dynamic','static')])
    result['criteria']['observed_and_paired']=audit['paired_verified'] and audit['safety_verified'] and audit['checked_columns']==24000 and not audit['violations']
    result['passed']=all(result['criteria'].values())
    result['schedule_sha256']=sh
    emit(sub/'stage3_gate.json',result)
    put(sub/'stage3_series.csv',[dict(series=j+1,recovery=result['recovery']['per_series'][j],
        **{k:x['per_series_gain'][j] for k,x in result['phases'].items()}) for j in range(30)])
    print(arm,'stage 3',result['passed'],flush=True)

def pipeline(n):
    import screens
    verify()
    farm.score_matrix('dev',n)
    for arm in ARMS:evaluate(arm,'dev')
    emit(ROOT/'frozen.json',{arm:digest(ROOT/arm/'policy.json') for arm in ARMS})
    import calibration_v3 as cal
    for arm in ARMS:
        cal.mechanics(arm)
        cal.first_gate(arm)
        for kind in ('check','dev'):cal.local(arm,kind)
    for arm in ARMS:screens.one(arm,'blind',n)
    farm.score_matrix('blind',n)
    for arm in ARMS:
        evaluate(arm,'blind')
        cal.local(arm,'blind')
    for arm in ARMS:pairs(arm,n)

if __name__=='__main__':
    if '--resume-after-dev' in sys.argv:
        while 'done matrix' not in (ROOT/'dev.progress').read_text():
            time.sleep(10)
    pipeline(int(sys.argv[1]))
