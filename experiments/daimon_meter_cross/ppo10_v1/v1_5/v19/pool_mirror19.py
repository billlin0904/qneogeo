from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import subprocess as sp,sys
B=Path(__file__).resolve().parent
def run(shard):
    with (B/'logs'/f'mirror{shard}.log').open('w') as f:
        sp.run([sys.executable,'-B','-u',str(B/'mirror19.py'),'mirror',str(shard),'4'],check=True,stdout=f,stderr=f,
                creationflags=getattr(sp,'CREATE_NO_WINDOW',0)|getattr(sp,'BELOW_NORMAL_PRIORITY_CLASS',0))
if __name__=='__main__':
    with ThreadPoolExecutor(4) as pool:list(pool.map(run,range(4)))
