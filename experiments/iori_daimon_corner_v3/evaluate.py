"""Rebuild matrices on duel03 + fresh10_live. show10 is never read during fitting."""
from cases import *
from escapes import context,options,Escape,COLS,guard,defense,Observation

def opponent(col,d,i):
    f=128 if d.x<i.x else 64
    b=f^192
    if col=='heavy':return [32|f|2]*5
    if col=='jab':return [33]*4
    if col=='throw':return [f]*4+[f,f|32,32,b|32,b,f,f]+[f|2]*5
    if col=='jump':return [16|f]*4+[0]*9+[512]*5
    return [0]*38

def trial(c,r,action,col,tape=None):
    c.load(HERE/'cases'/r['case'])
    ram=c.ram()
    d,i=fb.fighters(ram)
    i0,d0=life(i),life(d)
    stock=ram[0x84e2]
    ctx=context(d,i,stock,guard(i,d))
    assert ctx and stock==int(r['meter']),r
    route=Escape(ctx,action,d,i)
    script=None
    live=True
    cross=opened=thrown=pressed=success=0
    damage=[]
    active='unseen'
    observation=Observation(ctx)
    for t in range(1,161):
        if tape is not None:
            index=int(r['frame'])+t-1
            if index>=len(tape):break
            first=int(tape[index]['daimon_pad'])
        else:
            if script is None and d.routine in READY and d.hitstop<=0:
                script=opponent(col,d,i)
            first=script.pop(0) if script else (0 if script is None else guard(d,i))
        if not live:second=None
        else:
            second=route.tick(d,i,ram[0x84e2],ram[0x82b1])
            if second is None:live=False
            if route.note=='ab_closeC':pressed=t
        if second is None:second=defense(d,i)
        before=life(d)
        c.step(first,second)
        ram=c.ram()
        d,i=fb.fighters(ram)
        if active=='unseen' and (y:=observation.step(d)):active=y
        if i.animation in (51,57) and not opened:opened=t
        if opened and (i.x<d.x)==(route.fwd==64) and not cross:cross=t
        if 400<=i.animation<500:thrown=1
        if life(d)<before:damage.append((t,i.animation,ram[0x82b1],before-life(d)))
        if pressed and len(damage)==5 and [v[1] for v in damage]==[98,179,142,146,150] and [v[2] for v in damage]==[1,2,3,4,5]:success=1
        if not min(life(d),life(i)):break
    dealt,taken=d0-life(d),i0-life(i)
    spent=int(opened>0 and ctx.startswith('jd_') and action.startswith('gc'))
    escaped=int(not wall(d,i) and min(life(d),life(i))>0)
    return dict(case=r['case'],ctx=ctx,action=action,col=col,observed=active,
                rolled=opened,cross=cross,press=pressed,combo=success,
                damage=json.dumps(damage),thrown=thrown,spent=spent,escaped=escaped,
                dealt=dealt,taken=taken,net=dealt-taken,utility=dealt-taken+4*escaped-3*spent)

def main(task,out):
    rows=ref.rows(HERE/'cases/states.csv')
    old=[r for r in rows if r['set']!='holdout']
    new=[r for r in rows if r['set']=='holdout']
    if task=='fit':
        buckets={}
        for r in old:
            k=(r['mode'],int(r['gap'])<=50,int(r['meter'])>0)
            buckets.setdefault(k,[]).append(r)
        # Evenly spaced contexts. Include both endpoints of each gap stratum.
        group=[]
        for batch in buckets.values():
            batch.sort(key=lambda r:int(r['gap']))
            ids=range(len(batch)) if len(batch)<=8 else [round(k*(len(batch)-1)/7) for k in range(8)]
            keep=set(ids)
            # Include every metered long-distance block from the training set
            # where a forward cancel could put Iori within 47 after crossing.
            keep.update(j for j,r in enumerate(batch) if r['mode']=='block' and int(r['meter']) and int(r['gap'])>=74)
            group.extend(batch[k] for k in sorted(keep))
    else:group=new
    records=[]
    if task=='check':
        tapes={k:list(b) for k,b in itertools.groupby(ref.rows(SETS['holdout']/'frames.csv'),lambda r:r['round'])}
    with lab() as c:
        for r in group:
            st=HERE/'cases'/r['case']
            assert ref.sha(st)==r['sha']
            c.load(st);d,i=fb.fighters(c.ram())
            ctx=context(d,i,c.ram()[0x84e2],guard(i,d))
            assert ctx,r
            for a in options(ctx):
                if task=='check':records.append(trial(c,r,a,'tape',tapes[r['game']]))
                else:
                    for col in COLS:records.append(trial(c,r,a,col))
            print(r['case'],len(records),flush=True)
    dump(HERE/out,records)
if __name__=='__main__':
    assert sys.argv[1] in ('check','fit')
    main(*sys.argv[1:])
