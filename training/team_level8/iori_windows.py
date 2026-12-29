"""Offline only. Derive the four starts and pre-impact checkpoints from a cold replay."""
from pathlib import Path
import csv,json,sys
from review_guard import inputs,Match
from lab import word,signed

# Local frames index the recorded test set, never the policy.
# Snapshot before input at f. Include both early and late interventions.
POINTS={
  1: [(841,92,'normal_throw'),(1304,24,'rush'),(2270,24,'rush'),(3122,24,'rush'),
      (3273,60,'roll'),(3283,58,'normal_throw'),(3581,60,'roll'),(3591,58,'normal_throw'),(3734,44,'projectile')],
  5: [(385,148,'landing'),(746,158,'run_throw'),(1034,162,'blocked_low'),(1639,160,'run_throw'),(2086,92,'run_throw')],
 10: [(1545,130,'warp'),(2666,132,'warp'),(2979,176,'roll'),(3469,110,'landing'),(3783,150,'landing')],
 15: [(940,50,'dash_low'),(1005,48,'normal_throw'),(1133,70,'projectile'),(1201,45,'low_link'),
      (1252,30,'low'),(1347,26,'jump'),(1436,45,'normal_throw')]
}

def restore(src,out):
    meta,games,rows=inputs(src)
    out.mkdir(parents=True,exist_ok=False)
    total=0
    with Match(False) as m:
        m.side,m.me,m.them=0,0x8100,0x8300
        for _ in range(meta['intro']):m.step(0)
        pts={(n,f) for n,L in POINTS.items() for f,_,_ in L}|{(n,1) for n in POINTS}
        for z in rows[1:games[max(POINTS)-1]['end']+1]:
            n,f=z['round'],z['round_frame']
            if (n,f) in pts:
                assert z['who']==27
                m.c.save(out/f'{n}_{f}.state')
                pts.remove((n,f))
            m.step(z['p1'])
            if f:
                assert m.sample()[:7]==tuple(z[k] for k in ('hp','opp_hp','my_act','opp_act','gap','combo','meter')),z['frame']
                total+=1
        assert not pts
    (out/'origin.json').write_text(json.dumps(dict(path=str(src.resolve()),checked=total)),encoding='utf8')
    print('Checked',total,'active frames',len(list(out.glob('*.state'))),'states')

if __name__=='__main__':restore(*map(Path,sys.argv[1:]))
