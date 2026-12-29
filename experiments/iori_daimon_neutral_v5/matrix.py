"""Local 90-frame FBNeo game. Derive both primal and dual strategies, including time pressure."""
from actions import D,I,Move,standby,ready
from states import ROOT,lab,ref,fb,life
import csv,sys,os,itertools,json
from pathlib import Path
DATA=ROOT/'fixtures'
def build(index,jobs):
    with lab() as c,(ROOT/f'final{index}.csv').open('x',newline='') as out:
        w=csv.writer(out)
        w.writerow('id band d i dealt taken gap endgap dact iact progress payoff'.split())
        for z in ref.read(DATA/'index.json')[index::jobs]:
            path=DATA/z['file']
            assert z['sha256']==ref.sha(path)
            for a,b in itertools.product(D,I):
                c.load(path)
                d,i=fb.fighters(c.ram())
                assert ready(d) and ready(i)
                hp,opp=life(d),life(i)
                x,y=Move(a,d,i),Move(b,i,d)
                da=set();ia=set()
                for j in range(90):
                    u=x.pad(d,i) if x else None
                    v=y.pad(i,d) if y else None
                    if u is None:x=None;u=standby(d,i)
                    if v is None:y=None;v=standby(i,d)
                    c.step(u,v)
                    r=c.ram()
                    d,i=fb.fighters(r)
                    da.add(d.animation);ia.add(i.animation)
                    if not min(life(d),life(i)) or r[0xa83a]==r[0xa83b]==0:break
                hit=opp-life(i);hurt=hp-life(d)
                end=abs(d.x-i.x)
                delta=max(-1,min(1,(z['g']-end)/80))
                w.writerow([path.stem,z['band'],a,b,hit,hurt,z['g'],end,sorted(da),sorted(ia),delta,hit-hurt+delta])
            out.flush()
def solve(M):
    if sys.version_info[:2]==(3,10):
        sys.path.append(str(Path.home()/'AppData/Local/Programs/Python/Python310/Lib/site-packages'))
    from scipy.optimize import linprog
    import numpy as np
    def lp(A):
        r,c=A.shape
        z=linprog([0.]*r+[-1.],A_ub=np.c_[-A.T,np.ones(c)],b_ub=np.zeros(c),
                  A_eq=[[1.]*r+[0.]],b_eq=[1.],bounds=[(0.,None)]*r+[(None,None)],method='highs')
        assert z.success
        p=z.x[:-1].clip(min=0)
        return p/p.sum()
    p,q=lp(M),lp(-M.T)
    lo=float(min(p@M));hi=float(max(M@q))
    assert abs(hi-lo)<1e-7
    return dict(M=M.tolist(),p=p.tolist(),q=q.tolist(),v=lo,gap=abs(hi-lo))
def merge(n):
    import numpy as np
    rows=[]
    for j in range(n):
        with (ROOT/f'final{j}.csv').open() as f:rows.extend(csv.DictReader(f))
    assert len(rows)==len(ref.read(DATA/'index.json'))*len(D)*len(I)==len({(z['id'],z['d'],z['i']) for z in rows})
    # Exclude stale buffered input/projectiles on the passive control branch,
    # before reading attack payoffs. Every state contributes a complete grid.
    invalid={z['id'] for z in rows if z['d']==z['i']=='cover'
             and (max(json.loads(z['dact'])+json.loads(z['iact']))>=45 or
                  int(z['dealt']) or int(z['taken']))}
    rows=[z for z in rows if z['id'] not in invalid]
    print('invalid controls',sorted(invalid))
    tables={}
    for k in range(3):
        seg=[z for z in rows if int(z['band'])==k]
        for side,names in [('d',D),('i',I)]:
            print(k,side,[(name,sorted({v for z in seg if z[side]==name for v in json.loads(z[side+'act']) if v>=45 and v<250})) for name in names])
        for mode in ['base','hurryD','hurryI']:
            ds=D[1:] if mode=='hurryD' else D
            # A blind long-distance C stays a test column, never a forced loop.
            ii=I[1:] if mode=='hurryI' else I
            mult={'base':0,'hurryD':2,'hurryI':-2}[mode]
            M=np.array([[np.mean([float(r['payoff'])+mult*float(r['progress']) for r in seg
                       if r['d']==a and r['i']==b]) for b in ii] for a in ds])
            sol=solve(M)
            tables[f'{k}-{mode}']=dict(d=ds,i=ii,n=len(seg)//(len(D)*len(I)),**sol)
            print(k,mode,'p',np.round(sol['p'],3),'q',np.round(sol['q'],3))
    (ROOT/'equilibria.json').write_text(json.dumps(tables,indent=1))
if __name__=='__main__':
    if sys.argv[1]=='merge':merge(int(sys.argv[2]))
    else:build(int(sys.argv[1]),int(sys.argv[2]))
