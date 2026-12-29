"""Solve paired zero-sum wake/escape subgames with the offline SciPy environment."""
from pathlib import Path
from hashlib import sha256
import csv,itertools,json,sys
import numpy as np
from scipy.optimize import linprog

def solve(a):
    n,m=a.shape
    r=linprog([0.]*n+[-1.],A_ub=np.c_[-a.T,np.ones(m)],b_ub=np.zeros(m),
              A_eq=[[1.]*n+[0]],b_eq=[1],bounds=[(0,None)]*n+[(None,None)],method='highs')
    assert r.success,r.message
    return r.x[:-1]

def build(src,out):
    with src.open() as f:rows=list(csv.DictReader(f))
    assert all(r['case'].startswith(('a-','b-')) for r in rows)
    result=dict(source=sha256(src.read_bytes()).hexdigest(),games={})
    matrix=[]
    for ctx,items in itertools.groupby(sorted(rows,key=lambda x:x['ctx']),key=lambda x:x['ctx']):
        records=list(items)
        cols=list(dict.fromkeys(r['col'] for r in records))
        opts=list(dict.fromkeys(r['action'] for r in records))
        assert len(cols)==5
        states=set(r['case'] for r in records)
        M=np.zeros((len(opts),len(cols)))
        for j,name in enumerate(opts):
            for k,col in enumerate(cols):
                values=[r for r in records if r['action']==name and r['col']==col]
                assert {r['case'] for r in values}==states and len(values)==len(states)
                stats={x:np.mean([int(r[x]) for r in values]) for x in ('dealt','taken','escaped','spent','net','utility')}
                M[j,k]=stats['utility']
                matrix.append(dict(ctx=ctx,move=name,reply=col,cases=len(values),**stats))
        p=solve(M);q=solve(-M.T)
        # Two timings are retained even when their results match exactly.
        # Prefer the earlier timestamp when the payoff vector is identical.
        if 'gc11' in opts and np.array_equal(M[-1],M[-2]):p[-2]+=p[-1];p[-1]=0
        value=float(min(p@M))
        gap=float(max(M@q)-value)
        assert abs(gap)<1e-7
        result['games'][ctx]=dict(actions=opts,columns=cols,points=len(states),
            M=M.tolist(),p=p.tolist(),q=q.tolist(),value=value,gap=gap)
        print(ctx,len(states),dict(zip(opts,p.round(4))),round(value,3))
    out.mkdir()
    (out/'policy.json').write_text(json.dumps(result,indent=2))
    with (out/'matrix.csv').open('x',newline='') as f:
        wr=csv.DictWriter(f,fieldnames=list(matrix[0]))
        wr.writeheader()
        wr.writerows(matrix)

if __name__=='__main__':build(*map(Path,sys.argv[1:]))
