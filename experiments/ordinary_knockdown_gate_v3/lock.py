from common import *
from screens import pre_recovery
from subprocess import check_output
def verify_sources():
    old=read(OLD/'run_gate/protocol.json')
    files=[OLD/k for k in ['gate_criteria.md','lp_gate.py','ordinary_trial.py','pilot.py','reactions.py']]
    files.extend([base.L/'models/iori-arcade/policy.pt',base.L/'models/iori-guard/blue-epoch1000/guard-policy.pt',Path(r.R['core']['path']),base.L/'training/play_iori_arcade.py'])
    for f in files:assert old['hashes'][f.name]==digest(f),str(f)
    assert old['hashes']['iori_live_stage3.py@bc05548']==sha(check_output(['git','-C',str(base.L),'show','bc05548:training/iori_live_stage3.py']))
    h={f.name:digest(f) for f in [OLD/'terminal_core.py',OLD/'terminal_fast.py',OLD/'schedule.py',ROOT/'stats_v3.py',ROOT/'protocol.md',ROOT/'screens.py',ROOT/'common.py',ROOT/'normal_routes.py',ROOT/'ab_routes.py']}
    for name in ('spacing.py','lock.py','terminals.py','calibration_v3.py','evaluate_v3.py','fresh/protocol.md'):
        h[name]=digest(ROOT/name)
    for name in ('terminal_core.py','terminal_fast.py','schedule.py'):
        assert read(PREV/'seal.json')['hashes'][name]==h[name]
    return {**old['hashes'],**h}
def seal():
    import stats_v3 as st
    man=ROOT/'fresh/manifest.csv'
    assert digest(man)==read(ROOT/'fresh/verification.json')['manifest_sha256']=='fb4f91cb19b8baccaa81a0ac7f31f8dcd056390e535c2d7c635b651da7709096'
    xs=get(man)
    old=read(OLD/'run_gate/blind_manifest.json')+get(OLD/'pilot_manifest.csv')
    old+=read(PREV/'holdout.json')
    assert len(xs)==16
    for k in ('family','hit_ram'):
        keys={x[k] for x in xs}
        assert len(keys)==16 and keys.isdisjoint(x[k] for x in old)
    if not (ROOT/'holdout.json').exists():
        r.init()
        try:
            for x in xs:
                for k in ('state','opening','trace','context'):assert digest(x[k+'_path'])==x[k+'_sha']
                x['ab_at']=pre_recovery(x)
        finally:r.c.close()
        emit(ROOT/'holdout.json',xs)
    assert tuple(st.RESPONSES)==COLS
    sequences=[st.exogenous(k) for k in (st.NORMAL_SEED,st.AB_SEED,1319813,2319813,3319813)]
    assert len(set(int(u) for v0 in sequences for u in v0[-1].ravel()))==15000
    print(emit(ROOT/'seal.json',dict(holdout=digest(ROOT/'holdout.json'),manifest=digest(man),training=emit(ROOT/'training.json',panel('dev')),
        calibration=emit(ROOT/'calibration.json',panel('check')),hashes=verify_sources(),plans={k:options(k) for k in ('normal','ab')},
        exogenous=[[sha(a.tobytes()) for a in z] for z in sequences],columns=COLS,stage2_seeds=list(range(1,9)),bootstrap=5000,
        stage3_seeds=[st.NORMAL_SEED,st.AB_SEED])),flush=True)
def verify():
    d=read(ROOT/'seal.json')
    assert d['hashes']==verify_sources() and d['holdout']==digest(ROOT/'holdout.json')
    assert panel('dev')==read(ROOT/'training.json') and panel('check')==read(ROOT/'calibration.json')
if __name__=='__main__':seal()
