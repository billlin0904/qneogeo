"""Independent minimax LP per character/variant and stock. Scipy environment."""
from profiles17 import read,B
from schema17 import ROWS,COLS,form
import numpy as np, json,csv,collections
from scipy.optimize import linprog
def solve(m):
    n,k=m.shape
    lp=linprog([0]*n+[-1],np.c_[-m.T,np.ones(k)],np.zeros(k),[[1]*n+[0]],[1],
               bounds=[(0,None)]*n+[(None,None)],method='highs')
    assert lp.success
    p,q=lp.x[:n].clip(0),-lp.ineqlin.marginals
    gap=max(m@q)-min(p@m)
    assert max(abs(p.sum()-1),abs(q.sum()-1),abs(gap))<1e-7 and q.min()>=-1e-8
    return dict(pi=p.tolist(),dual=q.tolist(),floor=float(min(p@m)),gap=float(gap))
if __name__=='__main__':
    bank=json.loads((B/'profiles.json').read_text())
    grouped=collections.defaultdict(dict)
    for z in read('table'):
        i=(z['side'],z['row'],z['reply'])
        g=grouped[(form(z['ch'],z['ex']),z['stock'])]
        assert i not in g and abs(z['gap']-80)<=6 and (not z['head_key'] or z['jab_f']<z['head_key'] and z['jab_f']>0)
        g[i]=float(z['utility'])
    assert len(grouped)==102
    with (B/'results'/'equilibria.csv').open('w',newline='') as file:
        w=csv.writer(file);w.writerow(['form','stock','floor','gap',*ROWS,*COLS])
        for (k,st),d in sorted(grouped.items()):
            raw=np.array([[[d[s,row,r] for r in COLS] for row in ROWS] for s in (0,1)])
            m=raw.mean(axis=0)
            z=solve(m)
            spec=bank[k][str(st)]
            spec.update(matrix=m.tolist(),raw=raw.tolist(),**z)
            w.writerow([k,st,z['floor'],z['gap'],*z['pi'],*z['dual']])
    (B/'jump17.json').write_text(json.dumps(dict(rows=ROWS,cols=COLS,bank=bank),separators=(',',':')))
    print('LP',len(grouped),'grid',raw.shape)

