from shared import *
from actions_v2 import names
def launch():
 plan=read(ROOT/'plan.json');jobs={}
 for w,n in [(27,4),(2,3),(15,2)]:
  grp=[s for s in plan if s['who']==w]
  for i in range(n):jobs[str(len(jobs))]=grp[i::n]
 save(ROOT/'schedule.json',jobs)
 dest=ROOT/'branches';dest.mkdir()
 print(len(plan),sum(len(names(s)) for s in plan),flush=True)
 def run(k):
  command(HERE/'engine.py',['job',k],dest/f'{k}.log')
 with ThreadPoolExecutor(9) as pool:list(pool.map(run,jobs))
if __name__=='__main__':launch()
