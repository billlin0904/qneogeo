from base import *
from concurrent.futures import ThreadPoolExecutor
import time,subprocess as sp

def run(i):
 d=OUT/f'lane{i}'
 a=d/'attempt'
 for _ in range(600):
  if (a/'finish.json').exists():break
  time.sleep(2)
 else:raise RuntimeError('No finish marker '+str(i))
 time.sleep(1)
 if (a/'verified.json').is_file():return
 with (d/'verify.log').open('xb') as f:
  p=sp.run([sys.executable,'-B','-u',str(d/'verify.py'),'attempt'],cwd=d,creationflags=sp.CREATE_NO_WINDOW,stdout=f,stderr=sp.STDOUT)
  print(i,p.returncode,flush=True)
if __name__=='__main__':
 with ThreadPoolExecutor(5) as p:list(p.map(run,range(1,6)))
