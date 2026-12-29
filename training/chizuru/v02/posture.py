"""Distinguish a high whiff from a blocked close C. No policy, no CPU games."""
from routes import *
from lab import Match
import csv,subprocess as sp,concurrent.futures as cf

def probe(m,key,posture):
    # Fixed starting radius. Crouch 15 frames before testing, then keep holding down.
    other=32 if posture=='crouch' else 0
    for _ in range(15):m.step(0,other)
    before=m.sample()
    act=0
    for t in range(32):
        x=(32 if key=='2C' and t<12 else 0)|(2 if 2<=t<5 else 0)
        m.step(x,other)
        _,p,a,b,_,q,*_=m.sample()
        if a in (98,99,106):act=a
        if p<104:
            assert q==1
            break
    assert act==(106 if key=='2C' else 98)
    return dict(cpu=m.r[m.them+112],seat=m.side+1,move=key,target=posture,
                target_act=before[3],gap=before[4],act=act,damage=104-p)

def shard(path,cpus):
    with Match() as m,path.open('x',newline='') as f:
        w=None
        for cpu in cpus:
            for side in [0,1]:
                m.dummy(cpu,side,lag=148 if (cpu,side)==(37,1) else 151+side)
                snap=m.dir/'posture.state'
                m.c.save(snap)
                for k in ('5C','2C'):
                    for posture in ('stand','crouch'):
                        m.c.load(snap)
                        r=probe(m,k,posture)
                        if not w:
                            w=csv.DictWriter(f,fieldnames=list(r));w.writeheader()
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
    assert len(rows)==304
    with (dest/'controls.csv').open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    for move in ('5C','2C'):
        for posture in ('stand','crouch'):
            failed=set(int(r['cpu']) for r in rows if r['move']==move and r['target']==posture and int(r['damage'])==0)
            print(move,posture,len(failed),sorted(failed))
if __name__=='__main__':
    if len(sys.argv)>1:shard(Path(sys.argv[1]),list(map(int,sys.argv[2:])))
    else:main(ROOT/'runs/v02/posture')
