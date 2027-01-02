"""Zero-sum matrix fits. One vote per state, hold out complete arcade runs."""
from fork_meter import *
import numpy as np
from scipy.optimize import linprog

def game(M):
 def maxmin(A):
  n,k=A.shape
  x=linprog([0.]*n+[-1.],A_ub=np.c_[-A.T,np.ones(k)],b_ub=np.zeros(k),
            A_eq=[[1.]*n+[0]],b_eq=[1],bounds=[(0,None)]*n+[(None,None)],method='highs')
  if not x.success:raise ValueError(x.message)
  p=x.x[:-1].clip(0)
  return p/p.sum()
 p=maxmin(M);q=maxmin(-M.T)
 val=min(p@M);gap=max(M@q)-val
 assert -1e-8<=gap<1e-6
 return dict(p=p.tolist(),q=q.tolist(),value=val,gap=gap)

if __name__=='__main__':
 states=dataset();d=defaultdict(list);tables={}
 for row in states:
  st=row['st']
  assert st['src'] in (DEV[:12] if st['split']=='fit' else DEV[12:])
  if st['split']=='fit':d[cell(st)].append(row)
 for k,rows in sorted(d.items()):
  names=actions(rows[0]['st'])
  raw=np.array([[[r[0] for r in row['trials'][n]] for n in names] for row in rows])
  M=0.5+raw.mean(0)[:,:4]/208.
  t=tables[k]=dict(actions=names,columns=COLS,N=len(rows),M=M.tolist(),
      native=raw.mean(0)[:,4].tolist(),**game(M))
  print(k,t['N'],dict(zip(names,np.round(t['p'],2).tolist())),np.round(t['native'],1))
 assert len(d)==18
 save(OUT/'games.json',dict(tables=tables,hashes={p.name:sha(p) for p in sorted(FOLDER.glob('*.jsonl'))}))
