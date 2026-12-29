"""Test punish windows from recorded inputs, keeping the original game untouched."""
from review_guard import *
from lab import hp

def press(seq,i):
    if i>=len(seq):return 0
    return mask(seq[i])

def orient(k,right):
    return k if right else flip(k)

def attempt(m,path,n,cur,first,key,defense,limit=26):
    m.c.load(path)
    r=m.r
    assert r[0x8471]==129
    if defense!='cpu':
        # Local training fork. Change seat ownership only, no edit to ACT, HP, stun or positions.
        r[0x8471]=1
    h,b=hp(r,m.me),hp(r,m.them)
    start=cur+1
    p1,foe=word(r,0x8172),word(r,0x8372)
    a,b0=0,0
    gap=m.gap()
    odo=[]
    for t in range(start,first+limit+1):
        direction=m.face()
        if defense=='cpu': other=0
        elif defense=='roll':other=mask('6AB') if (t-start)%2==0 else 0
        elif defense=='jab':other=mask('2A') if (t-start)%2==0 else 32
        elif defense=='jump':other=mask('8')
        else:other=mask(defense)
        k=orient(mask('1'),direction)
        if t>=first:
            k=0 if t>=first+2 else orient(mask(key),direction)
        m.step(k,orient(other,not direction))
        x,y=word(r,0x8172),word(r,0x8372)
        if not a and x>=80:a=t
        if not b0 and (y<26 or 45<=y<=53 or 80<=y<=120):b0=t
        loss,deal=h-hp(r,m.me),b-hp(r,m.them)
        if deal or loss or (r[0x83e2]&96==32 and 0<r[0x8425]<128) or (r[0x81e2]&96==32 and 0<r[0x8225]<128):
            if loss or (r[0x81e2]&96==32 and 0<r[0x8225]<128):result='punished' if loss else 'reblock'
            elif r[0x83e2]&96==32:result='blocked'
            elif deal:result='hit'
            else:result='other'
            break
    else:result='miss'
    return dict(round=n,from_frame=cur,send=first,key=key,defense=defense,started=a,outcome=result,at=t,loss=loss,deal=deal,prior_opp=foe,
                own=x,opp=y,free_or_attack=b0,stop=r[0x8425],flags=r[0x83e2]&96,gap=m.gap())

def run(src):
    out=ROOT/'reviews'/src.name
    meta,g,rows=inputs(src)
    cases=[]
    with Match(False) as m:
        for z in replay(m,meta,rows):
            n,f=z['round'],z['round_frame']
            if n not in (1,4,5):continue
            guard,_,u,v=measure(m)
            if guard and (not rows[z['frame']-1].get('guard') or u['stop']>rows[z['frame']-1]['stop']):
                block=f
            z.update(guard=guard,stop=u['stop'])
            if u['routine']=='0x1d1c0' and u['rc']==6:
                path=m.dir/f'{n}-{f}.state'
                m.c.save(path)
                cases.append((n,block,f,path))
        print('pivots',len(cases),flush=True)
        with (out/'trials.csv').open('w',encoding='utf8',newline='') as file:
            writer=None
            for n,b,f,path in cases:
                hits={}
                for key in ('2B','2A','C','2C','A','D','2D','B'):
                    best=[]
                    for j in range(f+1,f+28):
                        g0=attempt(m,path,n,f,j,key,'cpu')
                        trials=[g0]
                        if g0['outcome']=='hit':
                            for d in ('4','1'):
                                trials.append(attempt(m,path,n,f,j,key,d))
                            if all(v['outcome']=='hit' for v in trials):
                                for d in ('roll','jab','jump'):
                                    trials.append(attempt(m,path,n,f,j,key,d))
                                if all(v['outcome']=='hit' for v in trials):
                                    best.append((j,g0['at'],g0['deal'],g0['free_or_attack']))
                        for tr in trials:
                            tr['block']=b
                            if writer is None:writer=csv.DictWriter(file,fieldnames=list(tr));writer.writeheader()
                            writer.writerow(tr)
                        if len(best)>=2:break
                    if best:hits[key]=best[0]
                file.flush()
                print(n,b,hits,flush=True)
if __name__=='__main__':run(Path(sys.argv[1]))
