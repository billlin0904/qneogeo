"""Fixed candidate windows on archived, disjoint P1 openings. Only fork on current/past observations."""
from lab import *
import gzip
from quake_timing import TIMES
WINDOW={99:(115,130,0),108:(140,160,8),170:(100,165,4)}
READY={0,1,2,21,22,23,45,46,47}|set(range(26,39))
def candidate(act,dt,start_gap,g,d,flag,stop):
    if act not in WINDOW or d not in READY or g<=70 or 0<stop<100 or (26<=d<=38 and flag==32):return False
    low,high,age=WINDOW[act]
    return dt==age and low<=start_gap<=high

def quake(c,r,snap,tag):
    restore(c,r,snap)
    hit,_=play(c,r,'cpu',2,length=96)
    assert hit['clean'],hit
    t0=0; seq=[];act=0;land=0
    for j in range(1,110):
        c.step(0,0)
        a,b,d,p,u,v,_,_=now(r)
        if not b:return
        if p==315:t0=j;break
    if not t0:return
    grounded=save(c,r,'land')
    for mode in ('cpu','CG','jump'):
        restore(c,r,grounded)
        if mode!='cpu':r[0x8471]=1
        key=0;actor=0;when=0;state=-1;dist=0;on=0;seq=[]
        for n in range(1,96):
            if n==TIMES[15][3]:
                state=now(r)[3];dist=gap(r)
                seq=list(command('quake','A',sign(r)))
            mask=seq.pop(0) if seq else 0
            opp=0 if mode=='cpu' else orient(96 if mode=='CG' else 16,-sign(r))
            c.step(mask,opp)
            a1,b1,d1,p1,*_=now(r)
            if n>42 and 130<=d1<200 and not actor:actor=d1
            if b1<b:when=n;on=d1;break
        yield dict(**tag,defense=mode,anchor=t0,offset=TIMES[15][3],opp_at_send=state,gap_at_send=dist,dmotion=actor,contact=when,damage=b-b1,d_act=on,loss=a-a1)

def run(c,r,net,neutral_net):
    out=[];checks=[];quakes=[]
    root=ROOT.parent/'runs'
    for index in range(10,50):
        stem=f'{30+102*index:04d}'
        meta=json.loads((root/(stem+'.json')).read_bytes())
        assert meta['side']==0 and meta['ex']==0 and meta['cpu']==15 and meta['lag']==150+index
        data=(root/(stem+'.csv.gz')).read_bytes()
        assert hashlib.sha256(data).hexdigest()==meta['trace']
        rows=list(csv.DictReader(gzip.decompress(data).decode().splitlines()))
        eng.setup(c,r,0,meta['lag'],15,0)
        assert hashlib.sha256(bytes(r)).hexdigest()==meta['sha'],stem
        assert len(rows)==meta['frames']
        prev=None
        for t,z in enumerate(rows,1):
            c.step(int(z['pad']),0)
            a,b,d,p,u,v,stop,flag=now(r)
            assert (a,b,d,p,u,v)==tuple(int(z[k]) for k in ('hp','opp','d','p','dx','px')),(stem,t)
            g=abs(u-v)
            if p!=prev:start=t;first=g
            prev=p
            if not candidate(p,t-start,first,g,d,flag,stop) or a<=0 or b<=0:continue
            snap=save(c,r,'fork')
            tag=dict(opening=stem,seen=start,first_gap=first,act=p,send=t+1,own=d,sha=snap[1])
            for mode in ('cpu','SG','CG','jump','AB'):
                restore(c,r,snap)
                y,_=play(c,r,mode,2,length=96)
                out.append(dict(**tag,**y))
                if mode=='cpu' and y['clean']:quakes.extend(quake(c,r,snap,tag))
            restore(c,r,snap)
        checks.append(dict(opening=stem,lag=meta['lag'],frames=len(rows),sha=meta['sha'],trace=meta['trace']))
        print('checked',index+1,len(out),len(quakes),flush=True)
        if out:write('holdout.csv',out)
        if quakes:write('quake.csv',quakes)
        write('checked.csv',checks)
if __name__=='__main__':eng.launch(run)
