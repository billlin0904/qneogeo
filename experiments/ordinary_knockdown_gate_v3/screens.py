"""Rebuild branch matrices, only reusing exact v1 continuation inputs for unchanged plans."""
from common import *
import itertools,struct
from concurrent.futures import ProcessPoolExecutor,as_completed
from collections import Counter
def pre_recovery(x):
    s=int(x['seat'])-1
    p,q=v.restore(state(x),x['hit_ram'],s)
    for t in range(150):
        if q.animation==309:return t-1
        (p,q),_=v.step(s,0,0)
    raise ValueError('missing first impact')
def cases(arm,kind):
    opts=options(arm)
    if kind!='check':return list(itertools.product(('reference',)+opts,COLS))
    if arm=='normal':
        return [('reference','crouch'),('low','crouch'),('throw','crouch'),('early_throw','stand'),('early_throw','crouch'),('bait','dp_c'),
            ('empty_low','stand'),('empty_low','crouch'),('yuri','stand'),('yuri','jab')]+[
            (m,k) for m in ('hop_c','hop_d') for k in ('jab','dp_a','dp_c')]+[
            (m,'back_roll') for m in opts]
    return list(itertools.product(('reference',)+opts,('crouch','jab','back_roll','dp_c')))
def do(job):
    arm,kind,x=job
    mod=get_module(arm)
    rows=[]
    for m,k in cases(arm,kind):
        z=mod.branch(x,m,k,kind!='check')
        z['source']='replayed_v3'
        rows.append(z)
    emit(folder(arm,kind)/(x['hit_ram']+'.json'),rows)
    return x['recording'],Counter(z['source'] for z in rows)
def one(arm,kind,n):
    if kind=='blind':
        assert (ROOT/arm/'policy.json').is_file() and (ROOT/'seal.json').is_file()
    dst=folder(arm,kind)
    dst.mkdir(parents=True,exist_ok=True)
    inputs=panel(kind)
    jobs=[(arm,kind,x) for x in inputs if not (dst/(x['hit_ram']+'.json')).exists()]
    print(arm,kind,len(jobs),'to do',flush=True)
    if jobs:
        with ProcessPoolExecutor(max_workers=n,initializer=setup) as pool:
            for i,f in enumerate(as_completed(pool.submit(do,j) for j in jobs),1):
                k,c=f.result()
                if i%5==1 or i==len(jobs):print(arm,kind,i,len(jobs),k,c,flush=True)
    allrows=load(arm,kind)
    assert len(allrows)==len(inputs)*len(cases(arm,kind))
    cols=list(dict.fromkeys(k for row in allrows for k in row))
    put(ROOT/arm/(kind+'_branches.csv'),[{k:x.get(k) for k in cols} for x in allrows])
    print(arm,kind,len(allrows),Counter(x['source'] for x in allrows),Counter(x['reason'] for x in allrows),
          'heading errors',sum(len(x['heading_errors']) for x in allrows),flush=True)
if __name__=='__main__':one(sys.argv[1],sys.argv[2],int(sys.argv[3]))
