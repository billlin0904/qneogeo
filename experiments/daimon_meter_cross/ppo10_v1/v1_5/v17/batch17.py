"""FBNeo headless decision, calibration and paired test driver."""
import sys, os, time, subprocess, concurrent.futures as cf, json
from pathlib import Path
ROOT17=Path(__file__).resolve().parent
TASK=sys.argv[1]
def pool(n):
    def job(j):
        for attempt in range(3):
            name=ROOT17/'logs'/f'{TASK}-{j:02d}-{attempt}.log'
            with name.open('ab') as f:
                code=subprocess.call([sys.executable,'-B','-u',__file__,TASK,str(n),str(j)],
                                     stdout=f, stderr=f, creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)|getattr(subprocess,'BELOW_NORMAL_PRIORITY_CLASS',0))
            if code==0:return
            print('retry',j,attempt,code,flush=True)
            time.sleep(3+j*.1)
        raise RuntimeError(name)
    t0=time.monotonic()
    with cf.ThreadPoolExecutor(n) as workers:
        fs=[]
        for j in range(n):
            fs.append(workers.submit(job,j));time.sleep(.4)
        while not all(f.done() for f in fs):
            time.sleep(20)
            print(round(time.monotonic()-t0),TASK,len(list((ROOT17/'runs'/TASK).glob('*.json'))),sum(f.done() for f in fs),flush=True)
        for f in fs:f.result()
    print('FINISHED',TASK,round(time.monotonic()-t0),flush=True)
if len(sys.argv)==3:
    pool(int(sys.argv[2]));sys.exit()
NPROCS,SHARD=map(int,sys.argv[2:4])
ARM17=ROOT17.parent/'v16_1' if TASK=='base' else ROOT17
sys.path.insert(0,str(ARM17))
exec((ROOT17/'headless.py').read_text(encoding='utf8'))
def bench(c,r,net,neutral):
    dest=ROOT17/'runs'/TASK
    dest.mkdir(parents=True,exist_ok=True)
    for i in range(SHARD,5100,NPROCS):
        rep,k=divmod(i,102);idx,side=divmod(k,2);cpu,ex=roster[idx]
        lag=150+rep;seed=170000+rep
        file=dest/f'{i:04d}.json'
        if file.exists():continue
        st=Path(tmp)/'opening.state'
        setup(c,r,side,lag,cpu,ex)
        c.save(st);c.load(st)
        sha=hashlib.sha256(bytes(r)).hexdigest()
        if TASK=='new':
            ref=json.loads((ROOT17/'runs'/'base'/file.name).read_text())
            assert (sha,seed,side,cpu,ex)==tuple(ref[k] for k in ('sha','seed','side','cpu','ex'))
        rows=fight(c,r,net,neutral,side,seed)
        f,_,_,hp,opp=rows[-1][:5]
        with gzip.open(file.with_suffix('.csv.gz'),'wt',encoding='utf8',newline='',compresslevel=1) as h:
            w=csv.writer(h);w.writerow('frame pad action hp opp d p dx px dy meter enemy_meter time_bcd events'.split());w.writerows(rows)
        if hp<=opp:shutil.copyfile(st,file.with_suffix('.state'))
        rec=dict(id=i,cpu=cpu,ex=ex,side=side,lag=lag,seed=seed,sha=sha,hp=hp,opp=opp,frames=f,
                 outcome='W' if hp>opp else 'L' if hp<opp else 'D',trace=digest(file.with_suffix('.csv.gz')))
        file.with_suffix('.part').write_text(json.dumps(rec));file.with_suffix('.part').replace(file)
        print('game',i,f,flush=True)
def run(c,r,net,neutral):
    assert Path(sys.modules['omega_live'].__file__).resolve().parent==ARM17
    if TASK in ('base','new'):bench(c,r,net,neutral)
    else:
        from calibrate17 import measure
        measure(c,r,net,neutral,setup,roster,Path(tmp),TASK,SHARD,NPROCS)
with TemporaryDirectory() as tmp:main(tmp)


