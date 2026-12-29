"""Solve four post-214D games offline using the original v0.3 utility scale."""
import csv
import json
import sys
from pathlib import Path
from hashlib import sha256
import numpy as np
from solve import solve, rows


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def build(root, dest):
    roster, cells = (root/sub/'combined.csv' for sub in ('roster','grid'))
    points = read(roster)
    assert len(points)==912
    clocks = {}
    for r in points:
        if r['defense']=='blocked':
            assert r['sent']==r['complete']=='0'
            continue
        assert r['complete']=='1' and r['pose']=='73' and r['final']=='0'
        tag = ':'.join(r[k] for k in ('cpu','side','wall'))
        item = [int(r[k]) for k in ('w','age','gap','x','y')]
        v = clocks.setdefault(tag,item)
        assert item[0]>=30 and abs(v[2]-item[2])<=2 and v[:2]+v[3:]==item[:2]+item[3:]
    assert len(clocks)==152
    data = read(cells)
    assert len(data)==1088
    tables = {}
    cols = ['stand','low','jab','jump6','dp']
    with (root/'matrix.csv').open('x',newline='') as f:
        out = csv.writer(f)
        out.writerow('table action response n damage taken net utility'.split())
        for wall in (0,1):
            for bar in (0,1):
                tag = f'ten-{wall}-{bar}'
                names = rows('wake',wall,bar)
                M = np.empty((len(names),len(cols)))
                for j,col in enumerate(cols):
                    states = None
                    for i,name in enumerate(names):
                        cell = [r for r in data if (r['context'],r['action'],r['response'])==(tag,name,col)]
                        group = {(int(r['cpu']),int(r['side'])):r['state'] for r in cell}
                        assert len(group)==len(cell) and set(group)=={
                            (c,s) for s in (0,1) for c in ((0,27) if col=='dp' else (0,2,27))}
                        if states is None:
                            states = group
                        assert group==states
                        stats = [np.mean([int(r[k]) for r in cell]) for k in ('damage','taken','net')]
                        M[i,j] = .5+stats[-1]/208
                        out.writerow([tag,name,col,len(cell),*stats,M[i,j]])
                result = solve(M)
                tables[tag] = dict(actions=names,columns=cols,M=M.tolist(),**result)
                print(tag,[(name,round(p,4)) for name,p in zip(names,result['p']) if p>1e-6])
    model = root.parent/'v03/model/chizuru_ppo.pt'
    with dest.open('x') as f:
        json.dump(dict(model=sha(model),roster=sha(roster),grid=sha(cells),clock=clocks,tables=tables),f,indent=1)


if __name__=='__main__':
    build(*map(Path,sys.argv[1:]))
