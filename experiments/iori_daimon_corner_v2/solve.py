"""Solve each HP-difference game, check the opponent dual, save policies without any online SciPy dependency."""
from fixtures import ref, ROOT
import json, csv, collections, sys
import numpy as np
from scipy.optimize import linprog
from corner_moves import ROWS,COLS,HOPS
# Reject AB when the preceding motion produces an unintended special. The original roll probes stay in the raw data.
ACTIONS=[a for a in ROWS if a!='roll']
def maximizer(m):
    r,c=m.shape
    z=linprog([0]*r+[-1], A_ub=np.c_[-m.T,np.ones(c)], b_ub=np.zeros(c),
        A_eq=[[1]*r+[0]], b_eq=[1],bounds=[(0,1)]*r+[(None,None)], method='highs')
    assert z.success,z.message
    p=z.x[:-1].clip(0,1)
    return p/p.sum()
def run(save=False):
    data=ref.rows(ROOT/'actions.csv')
    pts=ref.read(ROOT/'fit/points.json')
    extra=ref.rows(ROOT/'late.csv')
    cfg=dict(actions=ACTIONS,hop_actions=HOPS,extra=ref.sha(ROOT/'late.csv'),columns=COLS,steps=90,training=ref.sha(ROOT/'actions.csv'),games={})
    if save:
        assert len(data)==len(pts)*len(ROWS)*len(COLS)*4
        ids={(r['case'],r['row'],r['col'],r['style']) for r in data}
        assert len(ids)==len(data)
        assert {r['case'] for r in data}=={r['case'] for r in pts}
    for ctx in sorted(set(r['ctx'] for r in data)):
        group=[r for r in data if r['ctx']==ctx]
        n=len({r['case'] for r in group})
        m=np.array([[np.mean([int(r['net']) for r in group if r['col']==b and r['row']==a]) for b in COLS] for a in ACTIONS])
        p=maximizer(m)
        q=maximizer(-m.T)
        lo=float(min(p@m));hi=float(max(m@q))
        assert hi-lo<1e-7 and all(np.isfinite(m.ravel()))
        cfg['games'][ctx]=dict(points=n,M=m.tolist(),p=p.tolist(),q=q.tolist(),value=lo,duality_gap=hi-lo)
        sub=[r for r in extra+group if r['ctx']==ctx and r['row'] in HOPS]
        assert len(sub)==n*len(HOPS)*len(COLS)*4==len({(r['case'],r['row'],r['col'],r['style']) for r in sub})
        jump=np.array([[np.mean([int(r['net']) for r in sub if r['col']==b and r['row']==a]) for b in COLS] for a in HOPS])

        jp,jq=maximizer(jump),maximizer(-jump.T)
        assert max(jump@jq)-min(jp@jump)<1e-7
        cfg['games']['hop_'+ctx]=dict(points=n,M=jump.tolist(),p=jp.tolist(),q=jq.tolist(),value=float(min(jp@jump)),duality_gap=float(max(jump@jq)-min(jp@jump)))
        print(ctx,n,dict(zip(ACTIONS,p.round(3))),dict(zip(COLS,q.round(3))),round(lo,3))
        print(m.round(2))
    if save:
        with (ROOT/'policies.json').open('x') as f:json.dump(cfg,f,indent=2)
        with (ROOT/'policies.csv').open('x',newline='') as f:
            w=csv.writer(f);w.writerow(['context','action',*COLS,'nash','value'])
            for ctx,g in cfg['games'].items():
                for name,row,p in zip(HOPS if ctx.startswith('hop_') else ACTIONS,g['M'],g['p']):w.writerow([ctx,name,*row,p,g['value']])
if __name__=='__main__':run('--save' in sys.argv)

