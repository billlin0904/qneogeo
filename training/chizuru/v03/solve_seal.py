"""Make the independent tables for a low confirm ending in skill seal."""
from pathlib import Path
import csv
import json
import sys

import numpy as np
from solve_tenzui import read, sha, solve, rows


def build(root, path):
    practice,grid = (root/tag/'combined.csv' for tag in ('practice','grid'))
    clocks={}
    cases=read(practice)
    assert len(cases)==456
    for r in cases:
        if r['mode']=='ab':
            assert int(r['tech'])>0 and r['complete']=='1'
        elif r['mode']=='blocked':
            assert r['damage']=='0' and r['bar']=='1'
        else:
            assert r['complete']=='1' and r['final']=='0' and r['pose']=='73'
            key=':'.join(r[k] for k in ('cpu','side','wall'))
            clocks[key]=[int(r[k]) for k in ('w','age','gap','x','y')]
    assert len(clocks)==152 and min(v[0] for v in clocks.values())>=34
    data=read(grid)
    columns=['stand','low','jab','jump6']
    assert len(data)==768
    tables={}
    with (root/'matrix.csv').open('x',newline='') as f:
        wr=csv.writer(f)
        wr.writerow('game action defense n damage taken net payoff'.split())
        for wall in (0,1):
            for meter in (0,1):
                key=f'seal-{wall}-{meter}'
                names=rows('wake',wall,meter)
                M=np.empty((len(names),len(columns)))
                subset=[r for r in data if (int(r['wall']),int(r['bar']))==(wall,meter)]
                expected={(c,s) for c in (0,2,27) for s in (0,1)}
                ref=None
                for i,a in enumerate(names):
                    for j,b in enumerate(columns):
                        cell=[r for r in subset if r['action']==a and r['response']==b]
                        states={(int(r['cpu']),int(r['side'])):r['state'] for r in cell}
                        assert len(cell)==6 and set(states)==expected
                        if ref is None:
                            ref=states
                        assert ref==states
                        v=[np.mean([int(r[k]) for r in cell]) for k in ('damage','taken','net')]
                        M[i,j]=0.5+v[-1]/208
                        wr.writerow([key,a,b,len(cell),*v,M[i,j]])
                result=solve(M)
                tables[key]=dict(actions=names,columns=columns,M=M.tolist(),**result)
                print(key,[(n,round(p,4)) for n,p in zip(names,result['p']) if p>1e-6])
    with path.open('x') as f:
        json.dump(dict(clock=clocks,tables=tables,model=sha(root.parent/'v03/model/chizuru_ppo.pt'),
                       practice=sha(practice),grid=sha(grid)),f,indent=1)


if __name__=='__main__':
    build(*map(Path,sys.argv[1:]))
