"""Build strict 4 x 4 game tables, pooled by identical visible cues. System SciPy."""
from pathlib import Path
import numpy as np
from scipy.optimize import linprog
from collections import defaultdict
import json,csv,hashlib
B=Path(__file__).resolve().parent
R=('cover','ab','heavy','ab_throw')
C=('low','pressure','jump','wait')
def solve(m):
    n,k=m.shape
    r=linprog([0]*n+[-1],np.c_[-m.T,np.ones(k)],np.zeros(k),[[1]*n+[0]],[1],
               bounds=[(0,None)]*n+[(None,None)],method='highs')
    assert r.success
    p,q=r.x[:-1].clip(0),-r.ineqlin.marginals
    gap=max(m@q)-min(p@m)
    assert max(abs(gap),abs(sum(q)-1),abs(sum(p)-1))<1e-7 and min(q)>=-1e-8
    return dict(matrix=m.tolist(),pi=p.tolist(),dual=q.tolist(),floor=float(min(p@m)),gap=float(gap))
def groups(tag):
    src=sorted((B/tag).glob('*.csv'));assert len(src)==51,len(src)
    d=defaultdict(dict)
    for path in src:
        with path.open() as f:
            for z in csv.DictReader(f):
                assert 100<=int(z['lag'])<150
                key=tuple(z[k] for k in 'ch ex side lag gap src act ctx level first last multi'.split())
                loc=(z['row'],z['col']);assert loc not in d[key]
                d[key][loc]=z
    for k,v in d.items():
        assert len(v)==16
        yield k,np.array([[float(v[x,y]['utility']) for y in C] for x in R])
def main():
    sets=defaultdict(lambda:defaultdict(list))
    opening=list(groups('train'))
    for k,m in opening:
        ch,ex,side,lag,g,src,a,ctx,lev,first,last,multi=k
        for s in ('all',ctx,ctx+'/'+lev,f'{ch}.{ex}.{a}/{ctx}'):
            sets[s][side].append(m)
    tables={}
    with (B/'results/equilibria.csv').open('w',newline='') as f, (B/'results/payoffs.csv').open('w',newline='') as mf:
        w=csv.writer(f);w.writerow(['key','P1','P2','floor','dual_gap',*R,*C])
        v=csv.writer(mf);v.writerow(['key','row',*C])
        for key,d in sorted(sets.items()):
            if len(d)!=2:continue
            m=np.mean([np.mean(x,0) for x in d.values()],0)
            z=solve(m);z['samples']=[len(d[str(i)]) for i in [0,1]]
            tables[key]=z
            w.writerow([key,*z['samples'],z['floor'],z['gap'],*z['pi'],*z['dual']])
            for a,row in zip(R,m):v.writerow([key,a,*row])
    assert all(any(key.startswith(f'{c}.{e}.') for key in tables) for c,e in set(k[:2] for k,m in opening))
    payload=dict(rows=R,cols=C,tables=tables,training=len(opening))
    (B/'game20.json').write_text(json.dumps(payload,separators=(',',':')))
    print(len(opening),len(tables),max(x['gap'] for x in tables.values()))
if __name__=='__main__':main()
