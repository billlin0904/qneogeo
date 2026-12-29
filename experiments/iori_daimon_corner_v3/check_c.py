from cases import *
with lab() as c:
    samples=[]
    for r in ref.rows(HERE/'cases/states.csv'):
        if r['set']=='holdout' or r['mode']=='block' and int(r['meter'])==0:continue
        n=int(r['game'])
        for response in ('head','kick','neutral','walk','hook'):
            c.load(HERE/'cases'/r['case'])
            d,i=fb.fighters(c.ram())
            f=64 if d.x>i.x else 128
            abstart=10 if r['mode']=='block' else 1
            a=0
            old=life(d)
            record=dict(point=r['case'],gap=r['gap'],mode=r['mode'],style=response,rolled=0,cross=0,
                        g=999,foe=0,close=0,far=0,hit=0)
            for t in range(1,68):
                k=fb.guard(i,d)
                if abstart<=t<abstart+4:k=(f^192)|257
                if a and t-a==(31 if abstart==10 else 29):
                    record.update(g=abs(i.x-d.x),foe=d.animation,cross=int((f==128)==(i.x<d.x)))
                    k=2
                p0=20 if abstart==10 else 6
                p={'head':f|32|2,'kick':512,'neutral':0,'walk':f^192,'hook':2}[response] if t>=p0 else 0
                c.step(p,k)
                d,i=fb.fighters(c.ram())
                if i.animation in (51,57) and not a:a=t
                record['rolled']=int(a>0)
                if i.animation==98:record['close']=1
                if i.animation==99:record['far']=1
                if life(d)<old:record['hit']=i.animation
                if not min(life(i),life(d)):break
            samples.append(record)
    dump(HERE/'c_trials.csv',samples)
    print(Counter((r['mode'],r['style'],r['hit']) for r in samples))
