"""Separate per-opening offline AES client; old controllers, weights and files stay intact."""
from checkpoints import *
def seal():
 paths=[BASE/f for f in ['base.py','sense.py','meter_moves.py','meter_math.py','fork_meter.py','games_meter.py','train_meter.py','play_meter.py','run_fc.py']]
 paths+=[OUT/f for f in ['games.json','agent27.pt','agent2.pt','agent15.pt','training.json']]
 return {str(p):sha(p) for p in paths}
def start(i,delay):
 d=OUT/f'lane{i}'
 d.mkdir()
 for k in ['start.py','bridge.py','live.lua','inputs.lua','kof98.orig','verify.py','verify.lua']:
  shutil.copyfile(FC/k,d/k)
 duplicate(d/'bin')
 with (d/'run.log').open('xb') as f:
  return sp.Popen([sys.executable,'-B','-u',__file__,'one',str(i),str(delay)],cwd=d,stdout=f,stderr=sp.STDOUT,creationflags=sp.CREATE_NO_WINDOW)
def one(i,delay):
 d=OUT/f'lane{i}'
 assert read(OUT/'locked.json')==seal()
 sys.path.insert(0,str(d))
 import bridge
 from play_meter import Manager
 class Team(bridge.Team):
  def step(self,m):
   k,tag=super().step(m)
   if k&771:self.adapt.last=self.frame
   return k,tag
 bridge.Policy=Manager
 bridge.Team=Team
 sys.argv=['bridge.py','attempt',str(delay)]
 bridge.main()
def batch():
 assert inventory()==read(OUT/'frozen.json')
 save(OUT/'locked.json',seal())
 save(OUT/'comparison.json',dict(delays=DELAYS,old=list(map(str,OLD)),unit='full fresh CPU arcade run, no continue'))
 runs=[]
 for i,delay in enumerate(DELAYS,1):
  p=start(i,delay);runs.append(p)
  print(i,p.pid,flush=True)
  time.sleep(4)
 for j,p in enumerate(runs,1):print(j,p.wait(),flush=True)
if __name__=='__main__':
 if len(sys.argv)>1:one(*map(int,sys.argv[2:]))
 else:batch()
