"""Export the verified option pool and tabulate each gate separately. Do not alter v0.1."""
from routes import *
from lab import digest
from collections import Counter
import csv,json

def rows(path):
    with path.open(encoding='utf8') as f:return list(csv.DictReader(f))
def run(base):
    old=json.loads((base/'original.json').read_bytes())
    assert all(digest(ROOT/name)==sha for name,sha in old.items())
    checked=json.loads((base/'roster/eligible.json').read_bytes())
    assert checked['trials']==digest(base/'roster/trials.csv')
    assert all(digest(Path(__file__).parent/k)==v for k,v in checked['code'].items())
    trials=rows(base/'roster/trials.csv')
    posture=rows(base/'posture/controls.csv')
    direct=rows(base/'direct/direct.csv')
    assert len(trials)==4560 and len(posture)==304 and len(direct)==152
    assert all(r['passed']=='1' for r in direct)
    assert all(int(r['stop']) and not int(r['spent']) and not int(r['damage']) for r in trials if r['mode']=='guard')
    failed=sorted(set(int(r['cpu']) for r in posture if r['move']=='5C' and r['target']=='crouch' and int(r['damage'])==0))
    assert len(failed)==18
    assert all(int(r['damage']) for r in posture if r['move']=='2C' or r['target']=='stand')
    # Keep high punches out of the crouching policy even if a specific crouch guard was tall enough.
    pool={'close_c_whiff_on_crouch':failed,'approved':{},'direct_low_c':dict(
         command='2C > 2141236A',stock=1,zone='center',gap=32,target='crouching',allowed=list(range(38)),
         confirm_gate_before_frame=19,act=106,minimum_hits=1)}
    with (base/'metrics.csv').open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow('route zone confirmed_hits guard_contact_stop no_contact_stop passed_characters min_combo max_combo'.split())
        for name in ROUTES:
            for stage in ('center','corner'):
                group=[r for r in trials if r['stage']==stage and r['route']==name]
                hits=[int(r['max_hits']) for r in group if r['mode']=='hit_guard' and r['pass_test']=='1']
                reason=Counter(r['reason'] for r in group)
                ids=checked['approved'][name][stage]
                assert ids==[cpu for cpu in range(38) if sum(r['pass_test']=='1' and int(r['cpu'])==cpu for r in group)==4]
                w.writerow([name,stage,len(hits),reason['blocked_stop'],reason['no_guard_contact'],len(ids),min(hits or [0]),max(hits or [0])])
                if ids:
                    pool['approved'].setdefault(name,{})[stage]=dict(allowed=ids,
                         opening_gaps=sorted(set(int(r['gap']) for r in group)),meter=int(ROUTES[name][1] in ('2141236A','236236B','236236D')))
    pool['sources']={name:digest(base/name) for name in ['roster/trials.csv','posture/controls.csv','direct/direct.csv']}
    with (base/'candidate_pool.json').open('x',encoding='utf8') as f:json.dump(pool,f,indent=2)
    print('v0.1 files unchanged:',len(old),'cases:',len(trials)+len(posture)+len(direct))
if __name__=='__main__':run(ROOT/'runs/v02')
