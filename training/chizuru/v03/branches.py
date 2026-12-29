"""Paired short-horizon payoff cells. No CPU controls outside practice fixtures."""
import csv,json,sys,time,subprocess as sp,concurrent.futures as cf,hashlib
from moves import *
from calibrate import setup,wake,Match
from lab import digest
CPUS=(0,27,2)
def defend(d,w,zone):
    p=[0]*210
    if d in ('stand','low'):link.put(p,max(0,w-13),'4' if d=='stand' else '1',170)
    if d=='jab':
        for i in range(max(0,w-4),max(0,w-4)+24,4):link.put(p,i,'2A',2)
        link.put(p,max(0,w-4)+24,'1',139)
    if d.startswith('jump'):
        j=max(0,w-9) if zone=='wake' else (5 if d=='jump6' else 13)
        link.put(p,j,'8' if zone=='wake' else '7',12)
        link.put(p,j+12,'1',135)
    if d=='dp':
        j=max(0,w-8)
        link.put(p,j,'623C')
        link.put(p,j+12,'1',153)
    if d=='rush':
        link.put(p,0,'6',2);link.put(p,4,'6',20)
        link.put(p,24,'C',4);link.put(p,28,'1',125)
    if d=='hitguard':pass
    return p
def trial(m,start,cpu,side,wall,bar,z,name,defense,w,fid):
    m.c.load(start)
    a0,b0=m.sample()[:2];gap=m.gap()
    opt=Action(m,name,w)
    p=defend(defense,w,z)
    peak=follow=cast=throw=spent=blocked=0
    hits=[];last=b0;released=False
    for t in range(178 if z=='wake' else 170):
        key=None if released else opt.next(m)
        if key is None:
            released=True
            key=guard(m)
        ok=96 if defense=='hitguard' and last<b0 else p[t]
        m.step(key,flip(ok) if m.face() else ok)
        a,b,x,y,d,q,n,f,_=m.sample()
        peak=max(peak,q)
        cast|=int(x in (176,177,186,187))
        follow|=int(153<=x<=158)
        spent|=int(n<bar)
        throw|=int(y==424 and x in (208,209,210))
        blocked|=int(not q and 26<=y<=38 and (0<f<128 or 0<m.r[m.them+0x125]<128 or b<last))
        if b<last:hits.append([t+1,x,q,last-b])
        last=b
        if not a or not b:break
    return dict(context=table_key(z,wall,bar),cpu=cpu,side=side,gap=gap,clock=w,state=fid,
        action=name,response=defense,damage=b0-b,taken=a0-a,net=(b0-b)-(a0-a),peak=peak,
        cast=cast,follow=follow,spent=spent,throw=throw,blocked=blocked,
        stopped=int(opt.cancelled),frames=t+1,hits=json.dumps(hits,separators=(',',':')))
def collect(dest,cpu,side):
    with Match() as m,dest.open('x',newline='') as f:
        writer=None
        for wall in (0,1):
            for bar in (0,1):
                for z,back in zip(ZONES,(0,25,40,55,0)):
                    setup(m,cpu,side,wall,back,bar)
                    w=wake(m)[0] if z=='wake' else 0
                    s=m.dir/'arm.state';m.c.save(s)
                    fid=hashlib.sha256(bytes(m.r)).hexdigest()
                    ds=['stand','low','jab','jump6']+(['jump14','rush'] if z in ('jump','mid','far') else [])
                    if cpu!=2 and z in ('close','wake'):ds.append('dp')
                    for name in rows(z,wall,bar):
                        for d in ds+['hitguard']:
                            r=trial(m,s,cpu,side,wall,bar,z,name,d,w,fid)
                            if writer is None:
                                writer=csv.DictWriter(f,fieldnames=list(r));writer.writeheader()
                            writer.writerow(r)
                    f.flush()
def main(dest):
    dest.mkdir()
    start=time.monotonic()
    def part(i):
        p=dest/f'{i}.csv'
        with p.with_suffix('.log').open('xb') as f:
            sp.run([sys.executable,'-B',__file__,str(p),str(CPUS[i//2]),str(i%2)],stdout=f,stderr=sp.STDOUT,check=True)
        with p.open() as f:return list(csv.DictReader(f))
    with cf.ThreadPoolExecutor(6) as ex:records=sum(ex.map(part,range(6)),[])
    with (dest/'branches.csv').open('x',newline='') as f:
        wr=csv.DictWriter(f,fieldnames=list(records[0]));wr.writeheader();wr.writerows(records)
    print('rows',len(records),'frames',sum(int(r['frames']) for r in records),'seconds',round(time.monotonic()-start,2))
if __name__=='__main__':
    if len(sys.argv)>2:collect(Path(sys.argv[1]),*map(int,sys.argv[2:]))
    else:main(Path(sys.argv[1]))
