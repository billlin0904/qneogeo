"""Sweep the two input times on a common save of the j.C -> crouching A route."""
from link import *
def scan(dest,cpu,wall,hold):
    with Match() as m,dest.open('x',newline='') as f:
        fixture(m,cpu,0,wall)
        s=m.dir/'low.state'
        p=BOOK['2A_A'][0]
        for t in range(45):m.step(p[t],160 if m.sample()[1]<104 else 0)
        assert m.sample()[2]==88
        m.c.save(s)
        w=csv.writer(f)
        w.writerow('cpu wall button first repeat low_frame clone_frame attack_frame block_frame hit_frame rush'.split())
        for key in 'ABCD':
            for first in range(49,61):
                # In one-frame steps through 63214, start only after 2A has begun.
                step=min(2,(first-45)//4)
                for gap in [0,*range(2,20)]:
                    pad=[32]*105
                    start=first-4*step
                    for j,n in enumerate('6321'):
                        pad[start+j*step:start+(j+1)*step]=[mask(n)]*step
                    pad[first:]=[0]*(105-first)
                    put(pad,first,'4'+key,min(gap-1,hold) if gap else 24)
                    if gap:put(pad,first+gap,key,3)
                    m.c.load(s)
                    low=cast=attack=block=hit=peak=0;last=m.sample()[1]
                    for t in range(45,100):
                        m.step(pad[t],160)
                        _,h,x,y,d,q,bar,freeze,_=m.sample()
                        if x==88 and h<last and q==2:low=t+1
                        if x==141 and not cast:cast=t+1
                        if x==142 and not attack:attack=t+1
                        if x==142 and h<last:
                            if q==3 and low:hit=t+1
                            if 26<=y<=38 and q==0:block=t+1
                        last=h;peak=max(peak,q)
                        if hit or block or (t>74 and not cast):break
                    w.writerow([cpu,wall,key,first+1,first+gap+1 if gap else 'hold',low,cast,attack,block,hit,peak])
def main(hold):
    root=OUT/('timing' if hold==1 else f'timing_h{hold}');root.mkdir()
    def job(i):
        a,b=divmod(i,2)
        cpu=(0,2,27)[a]
        path=root/f'c{cpu}_{b}.csv'
        with path.with_suffix('.log').open('xb') as f:
            subprocess.run([sys.executable,'-B',__file__,str(path),str(cpu),str(b),str(hold)],stdout=f,stderr=f,check=True)
        with path.open() as f:return list(csv.DictReader(f))
    with concurrent.futures.ThreadPoolExecutor(6) as ex:rows=sum(ex.map(job,range(6)),[])
    assert len(rows)==6*4*12*19
    print('trials',len(rows),{k:sum(int(r[k])>0 for r in rows) for k in ('low_frame','clone_frame','attack_frame','block_frame','hit_frame')})
if __name__=='__main__':
    if len(sys.argv)>2:scan(Path(sys.argv[1]),*map(int,sys.argv[2:]))
    else:main(int(sys.argv[1]) if len(sys.argv)==2 else 1)
