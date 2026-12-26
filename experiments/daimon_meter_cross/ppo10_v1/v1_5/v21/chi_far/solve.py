"""Zero-sum local games. One matrix per observed Chizuru ACT, equal weight to each side."""
from pathlib import Path
import csv,hashlib,json,sys
import numpy as np
from collections import defaultdict
B=Path(__file__).resolve().parent
sys.path.insert(0,str(B.parents[1]/'v20'))
from solve20 import solve
R=['cover','roll','farD','stump']
C=['low','pressure','jump','wait']
def hashof(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    data=B/'branches.csv'
    with data.open() as f:rows=list(csv.DictReader(f))
    table=defaultdict(dict)
    for z in rows:
        assert int(z['lag']) in (110,122)
        key=(int(z['act']),int(z['side']),int(z['lag']),z['sha'])
        cell=(z['arm'],z['reply'])
        assert cell not in table[key]
        table[key][cell]=float(z['utility'])
    tables={}
    for act in (99,108,170):
        by=defaultdict(list)
        for (p,s,lag,_),a in table.items():
            assert len(a)==16
            if p==act:by[s,lag].append([[a[i,j] for j in C] for i in R])
        assert len(by)==4 and min(map(len,by.values()))>=3
        m=np.mean([np.mean(x,axis=0) for x in by.values()],axis=0)
        z=solve(m);z['samples']=sum(map(len,by.values()))
        tables[act]=z
        print(act,z['samples'],np.round(z['pi'],5),np.round(m.min(1),6),z['gap'])
    obj=dict(tables=tables,rows=R,cols=C,source=hashof(data),timing=hashof(B/'timing.py'))
    (B/'game.json').write_text(json.dumps(obj,indent=2))
    with (B/'matrix.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['act','arm',*C,'nash','floor','dual_gap','samples'])
        for act,z in tables.items():
            for i,name in enumerate(R):
                w.writerow([act,name,*z['matrix'][i],z['pi'][i],z['floor'],z['gap'],z['samples']])
if __name__=='__main__':main()
