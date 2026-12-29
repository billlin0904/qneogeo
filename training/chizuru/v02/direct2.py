"""Additional direct crouching C cancel against a passive crouch and crouch block."""
from routes import *
from lab import Match
import csv,subprocess as sp,concurrent.futures as cf

def direct(m,mode):
    for _ in range(15):m.step(0,32)
    pads=[32,32,34,34,34,32]+motion('2141236A')
    prev=104
    events=[]
    guarded=pressed=False
    for t in range(105):
        if t==18:
            # Only directions have been entered. Refuse the final A until confirmed.
            pressed=len(events)==1 and events[0][1:3]==[106,1] and hp(m.r,m.me)==104
        key=pads[t] if t<len(pads) and (t<18 or pressed) else 0
        target=96 if mode=='guard' or prev<104 else 32
        m.step(key if m.face() else flip(key),flip(target) if m.face() else target)
        _,p,x,y,d,q,bar,freeze,_=m.sample()
        if 26<=y<=38 and 0<freeze<128:guarded=True
        if p<prev:events.append([t+1,x,q,prev-p])
        prev=p
    ok=(guarded and not pressed and not events and bar==1 if mode=='guard' else
        pressed and [e[1:3] for e in events]==[[106,1],[178,2]] and bar==0)
    return dict(cpu=m.r[m.them+112],seat=m.side+1,mode=mode,confirm=int(pressed),
                damage=104-prev,passed=int(ok),events=events)

def shard(path,cpus):
    with Match() as m,path.open('x',newline='') as f:
        w=None
        for cpu in cpus:
            for side in [0,1]:
                m.dummy(cpu,side,stock=1,lag=148 if (cpu,side)==(37,1) else 151+side)
                snap=m.dir/'direct.state';m.c.save(snap)
                for mode in ('hit_guard','guard'):
                    m.c.load(snap)
                    r=direct(m,mode)
                    if not w:w=csv.DictWriter(f,fieldnames=list(r));w.writeheader()
                    w.writerow(r)

def main(dest):
    dest.mkdir(exist_ok=False)
    def job(i):
        for j in range(3):
            path=dest/f'{i}-{j}.csv'
            with path.with_suffix('.log').open('xb') as log:
                if sp.call([sys.executable,'-B',__file__,str(path),*map(str,range(i,38,8))],stdout=log,stderr=sp.STDOUT)==0:
                    with path.open() as f:return list(csv.DictReader(f))
        raise RuntimeError(path)
    with cf.ThreadPoolExecutor(8) as ex:rows=[r for sub in ex.map(job,range(8)) for r in sub]
    assert len(rows)==152
    with (dest/'direct.csv').open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    print('total',len(rows),'failed',sum(r['passed']=='0' for r in rows))
    print([r for r in rows if r['passed']=='0'][:3])
if __name__=='__main__':
    if len(sys.argv)>1:shard(Path(sys.argv[1]),list(map(int,sys.argv[2:])))
    else:main(ROOT/'runs/v02/direct')
