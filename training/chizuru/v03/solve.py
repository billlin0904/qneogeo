"""Use system Python + SciPy offline. The game runtime reads only the solved tables."""
from collections import defaultdict,Counter
from pathlib import Path
from hashlib import sha256
import csv,json,sys
import numpy as np
from scipy.optimize import linprog
from moves import ZONES,rows,table_key

def solve(M):
    # Primal: largest guaranteed payoff against any one opponent column.
    n,k=M.shape
    def lp(c,A,b):
        r=linprog(c,A_ub=A,b_ub=b,A_eq=[np.ones(len(c))],b_eq=[1],bounds=(0,None),method='highs')
        if not r.success:raise ArithmeticError(r.message)
        p=r.x.clip(0);return p/p.sum()
    def maxmin(A):
        n,k=A.shape
        result=linprog([0.]*n+[-1.],A_ub=np.c_[-A.T,np.ones(k)],b_ub=np.zeros(k),
                       A_eq=[[1.]*n+[0]],b_eq=[1],bounds=[(0,None)]*n+[(None,None)],method='highs')
        if not result.success:raise ArithmeticError(result.message)
        val=result.x[-1]
        # Among tied optimal strategies prefer the higher mean vs uniform play.
        return lp(-A.mean(1),-A.T,np.full(k,-val+1e-9))
    p=maxmin(M);q=maxmin(-M.T)
    lo=float(min(p@M));hi=float(max(M@q))
    assert -1e-8<=hi-lo<1e-6,(lo,hi)
    return dict(p=p.tolist(),q=q.tolist(),value=lo,gap=hi-lo)
def build(root):
    source=root/'grid/branches.csv'
    with source.open() as f:data=list(csv.DictReader(f))
    cells=defaultdict(dict)
    for r in data:
        key=r['context'],r['action'],r['response']
        idx=int(r['cpu']),int(r['side'])
        assert idx not in cells[key]
        assert int(r['net'])==int(r['damage'])-int(r['taken'])
        cells[key][idx]=r
    assert len({r['state'] for r in data})==120
    tables={}
    with (root/'matrix.csv').open('x',newline='') as f:
        out=csv.writer(f)
        out.writerow('context action response count mean_damage mean_taken mean_net payoff'.split())
        for zone in ZONES:
            for wall in (0,1):
                for meter in (0,1):
                    ctx=table_key(zone,wall,meter);names=rows(zone,wall,meter)
                    columns=['stand','low','jab']+(['jump6','jump14','rush'] if zone in ('jump','mid','far') else ['jump6','dp'])
                    M=np.empty((len(names),len(columns)))
                    for j,col in enumerate(columns+['hitguard']):
                        ref=None
                        for i,name in enumerate(names):
                            d=cells[ctx,name,col]
                            assert set(d)=={(c,s) for c in ((0,27) if col=='dp' else (0,27,2)) for s in (0,1)}
                            prefix={ix:r['state'] for ix,r in d.items()}
                            if ref is None:ref=prefix
                            assert ref==prefix
                            if col=='hitguard':continue  # link probe, not a strategic response
                            stats=[np.mean([int(r[a]) for r in d.values()]) for a in ('damage','taken','net')]
                            M[i,j]=.5+stats[-1]/208
                            out.writerow([ctx,name,col,len(d),*stats,M[i,j]])
                    sol=solve(M)
                    tables[ctx]=dict(actions=names,columns=columns,M=M.tolist(),**sol)
                    print(ctx,' '.join(f'{n}={p:.3f}' for n,p in zip(names,sol['p']) if p>0.0001),round(sol['value'],4))
    assert len(tables)==20
    with (root/'games.json').open('x') as f:
        json.dump(dict(tables=tables,source=sha256(source.read_bytes()).hexdigest(),inputs={n:sha256((Path(__file__).parent/n).read_bytes()).hexdigest() for n in ['moves.py','branches.py','solve.py']}),f,indent=1)
if __name__=='__main__':build(Path(sys.argv[1]))
