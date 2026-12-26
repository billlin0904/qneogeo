from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess as sp,sys,time
B=Path(__file__).resolve().parent
def main():
    task,n=sys.argv[1],int(sys.argv[2])
    assert task in ('trainset','holdout','bench','choi','extra','valid','probe')
    for folder in ('logs','runs','results'):(B/folder).mkdir(exist_ok=True)
    def job(i):
        for retry in range(3):
            path=B/'logs'/f'{task}-{i:02d}-{retry}.log'
            with path.open('ab') as log:
                script='bench19.py' if task=='bench' else 'sweep19.py'
                rc=sp.call([sys.executable,'-B','-u',str(B/script),task,str(i),str(n)],stdout=log,stderr=log,
                      creationflags=getattr(sp,'CREATE_NO_WINDOW',0)|getattr(sp,'BELOW_NORMAL_PRIORITY_CLASS',0))
            if not rc:return
            print('retry',i,retry,rc,flush=True);time.sleep(3)
        raise RuntimeError(path)
    start=time.monotonic()
    with ThreadPoolExecutor(n) as exe:
        jobs=[]
        for i in range(n):
            jobs.append(exe.submit(job,i));time.sleep(.4)
        while not all(j.done() for j in jobs):
            time.sleep(10)
            for j in jobs:
                if j.done():j.result()
            print(task,int(time.monotonic()-start),sum(j.done() for j in jobs),'finished workers, files',
                  len(list((B/'runs').glob('*.json'))) if task=='bench' else len(list((B/'results').glob(task+'-*.csv'))),flush=True)
        for j in jobs:j.result()
    print('finished',task,round(time.monotonic()-start,1))
if __name__=='__main__':main()
