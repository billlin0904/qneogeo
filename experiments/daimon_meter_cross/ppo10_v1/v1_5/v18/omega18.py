"""Post hoc exact hitstop audit for both sets of 100 Omega games. No agent or tuning."""
from engine18 import *
import engine18
from guard18 import contact
from concurrent.futures import ThreadPoolExecutor
import subprocess as sp
def run(c,r,net,neutral):
    shard,n=map(int,sys.argv[2:4]);temp=Path(engine18.tmp)/'opening.state'
    def job(i,arm,root):
        path=root/f'{i:04d}.json'
        while not path.exists():time.sleep(2)
        z=json.loads(path.read_bytes());side=z['side'];db=0x8100+512*side;pb=0x8300-512*side
        setup(c,r,side,z['lag'],36,1)
        c.save(temp);c.load(temp)
        assert hashlib.sha256(bytes(r)).hexdigest()==z['sha']
        lines=gzip.decompress(path.with_suffix('.csv.gz').read_bytes()).splitlines()[1:]
        count=0;start=0;prevp=-1;matched=0
        for row in lines:
            t,pad,act,h,k,d,p,dx,px,dy,m,om,clock,ev=row.split(b',',13)
            stop=r[db+0x125];hp=read_life(r)[1-side]
            if prevp==159 and not start:start=int(t)-1;count=0
            if prevp!=159:start=0
            c.step(0,int(pad)) if side else c.step(int(pad),0)
            da,pa=fighters(r)[::1-2*side]
            assert (da.animation,pa.animation,da.x,pa.x,*read_life(r)[::1 if side else -1])==tuple(map(int,[d,p,dx,px,h,k])),(i,arm,t)
            matched+=1
            if start and contact(stop,r[db+0x125]):
                flags=r[db+0xe2]&96
                res='block' if flags==32 and 26<=da.animation<=38 else 'hit' if flags==96 else 'unknown'
                count+=1
                w.writerow([i,arm,side,start,int(t),int(t)-start,count,res,hp-int(h),act.decode(),int(pad),da.animation])
            prevp=pa.animation
        assert matched==z['frames']
        print('verified',i,arm,matched,flush=True)
    with (B18/'results'/f'omega-trace-{shard}.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow('id arm side start frame age contact result damage decision pad d_act'.split())
        for arm,root in [('v17',ARM17/'runs'/'new'),('v18',B18/'runs')]:
            for j in range(shard,100,n):
                i=(j//2)*102+100+(j%2);job(i,arm,root);f.flush()
if __name__=='__main__':
    if len(sys.argv)==2:
        n=int(sys.argv[1])
        def work(j):
            for retry in range(3):
                with (B18/'logs'/f'omega-{j}-{retry}.log').open('wb') as f:
                    rc=sp.call([sys.executable,'-B','-u',__file__,'replay',str(j),str(n)],stdout=f,stderr=f,
                            creationflags=getattr(sp,'CREATE_NO_WINDOW',0)|getattr(sp,'BELOW_NORMAL_PRIORITY_CLASS',0))
                if not rc:return
            raise RuntimeError(('omega',j))
        with ThreadPoolExecutor(n) as pool:list(pool.map(work,range(n)))
    else:launch(run)
