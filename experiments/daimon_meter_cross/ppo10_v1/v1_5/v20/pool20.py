from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess as sp,sys,time,json
B=Path(__file__).resolve().parent
task,n=sys.argv[1],int(sys.argv[2])
assert task in ('train','bench','check','human','smoke')
for p in ('logs','runs','results','train','check','human'): (B/p).mkdir(exist_ok=True)
def worker(i):
    log=B/'logs'/f'{task}-{i:02}.log'
    script=dict(bench='bench20',smoke='bench20',train='sample20',check='sample20',human='human_test20')[task]
    for attempt in range(3):
        logfile=log if not attempt else log.with_suffix(f'.retry{attempt}.log')
        with logfile.open('ab') as f:
            ret=sp.call([sys.executable,'-u','-B',str(B/(script+'.py')),task,str(i),str(n)],stdout=f,stderr=f,
                creationflags=getattr(sp,'CREATE_NO_WINDOW',0)|getattr(sp,'BELOW_NORMAL_PRIORITY_CLASS',0))
        if not ret:return
        print('retry',i,attempt,ret,flush=True);time.sleep(2+i*.2)
    raise RuntimeError((log,ret))
start=time.time()
with ThreadPoolExecutor(n) as pool:
    jobs=[]
    for i in range(n):
        jobs.append(pool.submit(worker,i));time.sleep(.26)
    while not all(j.done() for j in jobs):
        time.sleep(12)
        print(task,round(time.time()-start),sum(j.done() for j in jobs),len(list((B/'runs').glob('*.json'))) if task=='bench' else len(list((B/task).glob('*.csv'))),flush=True)
    for j in jobs:j.result()
print('FINISHED',task,round(time.time()-start))
