"""Frozen continuation farm. Memoize by complete FBNeo state, 40-frame context and rollout seed."""
from common import *
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor,as_completed
from lock import verify
def cache_root(key):
    return (ROOT/'cache') if (ROOT/'cache'/(key+'.ctx')).is_file() else OLD/'run_gate/cache'
def source(key):
    src=cache_root(key)
    raw=gzip.decompress((src/(key+'.gz')).read_bytes())
    meta=(src/(key+'.ctx')).read_bytes()
    assert sha(raw+meta)==key
    ctx=json.loads(meta)
    assert len(ctx['history'])==40 and all(len(row)==15 for row in ctx['history'])
    return raw,ctx
def init():
    global runner
    import terminal_fast as runner
    runner.setup()
def respath(group,name):
    if group=='matrix':
        old=OLD/'run_gate/terminal/dev'/(name+'.json')
        if old.exists():return old
        old=PREV/'terminal/matrix'/(name+'.json')
        if old.exists():return old
    return ROOT/'terminal'/group/(name+'.json')
def rollout(job):
    group,name,seeds=job
    tic=time.monotonic()
    key=name.split('_')[0]
    raw,ctx=source(key)
    tmp,c,*_=runner.setup()
    st=Path(tmp.name)/(name+'.state')
    st.write_bytes(raw)
    stats={}
    try:
        c.load(st)
        ram=c.ram()
        p,q=r.fighters(ram)
        assert [p.hp,q.hp]==ctx['history'][-1][5:7]
        assert [p.animation,q.animation,p.x,q.x]==ctx['history'][-1][1:5]
        scores=runner.play_many(st,seeds,context=ctx,stats=stats)
    finally:st.unlink(missing_ok=True)
    for val in scores.values():
        i,j=val['hp']
        assert val['reason'] in ('KO','TIME') and val['score']==float(i>j)+.5*(i==j)
    dst=respath(group,name)
    assert ROOT in dst.parents
    emit(dst,dict(scores=scores,stats=stats))
    return len(seeds),stats['steps'],stats['logical_steps'],time.monotonic()-tic
def matrix_jobs(arm,kind):
    return {x['handoff']:list(range(1,9)) for x in load(arm,kind) if x['handoff']}
def score(group,jobs,n,log):
    verify()
    todo=[(group,key,seeds) for key,seeds in jobs.items() if not respath(group,key).exists()]
    def line(*args):
        t=' '.join(map(str,args))
        with open(ROOT/(log+'.progress'),'a',encoding='utf-8') as fh:print(time.strftime('%H:%M:%S'),t,file=fh)
        print(t,flush=True)
    line(group,'total',len(jobs),'pending',len(todo),'workers',n)
    if todo:
        tic=time.monotonic()
        steps=logical=0
        with ProcessPoolExecutor(max_workers=n,initializer=init) as pool:
            futures=[pool.submit(rollout,j) for j in todo]
            for i,f in enumerate(as_completed(futures),1):
                ns,s,l,d=f.result()
                steps+=s
                logical+=l
                if i==1 or not i%10 or i==len(todo):
                    line(i,'/',len(todo),'elapsed_s',int(time.monotonic()-tic),'last_s',round(d,1),'steps',steps,logical)
    for key,seeds in jobs.items():
        source(key.split('_')[0])
        data=read(respath(group,key))
        assert sorted(map(int,data['scores']))==seeds
    line('done',group)
def score_matrix(kind,n):
    if kind=='blind':
        for arm in ('normal','ab'):assert (ROOT/arm/'policy.json').is_file()
    jobs={}
    for arm in ('normal','ab'):
        row=matrix_jobs(arm,kind)
        print(arm,kind,len(row),flush=True)
        jobs.update(row)
    score('matrix',jobs,n,kind)
if __name__=='__main__':score_matrix(sys.argv[1],int(sys.argv[2]))
