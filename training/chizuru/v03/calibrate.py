"""Measure 2D recovery clocks, with no opponent input. Do not write to an existing run."""
from pathlib import Path
import concurrent.futures as cf, subprocess as sp, json, csv, sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'wake01'))
from link import fixture,Match,ROOT,mask,flip,signed,digest

def setup(m,cpu,side,wall,back,stock):
    fixture(m,cpu,side,wall,back)
    m.r[m.me+0x1e2]=stock

def sweep(t):
    return mask('2') if t<2 else mask('2D') if t<8 else 0

def wake(m):
    for t in range(53):
        m.step(sweep(t) if m.face() else flip(sweep(t)))
    state=m.dir/'w.state'
    m.c.save(state)
    h,v,x,y,d,*_=m.sample()
    up=False
    for w in range(90):
        m.step(0)
        a=m.sample()[3]
        if a==72:up=True
        elif up:
            assert a==0 and 0<v<104 and h==104,(a,h,v)
            m.c.load(state)
            return w,d,x,y
    raise AssertionError((v,x,y,d))

def part(idx,root):
    with Match() as m,(root/f'{idx}.csv').open('x',newline='') as f:
        wr=csv.writer(f)
        for cpu in range(idx,38,6):
            for side in range(2):
                for wall in range(2):
                    setup(m,cpu,side,wall,0,0)
                    wr.writerow([cpu,side,wall,*wake(m)])
                    f.flush()

def main(root):
    root.mkdir()
    def run(i):
        with (root/f'{i}.log').open('xb') as f:
            sp.run([sys.executable,'-B',__file__,str(root),str(i)],stdout=f,stderr=sp.STDOUT,check=True)
        with (root/f'{i}.csv').open() as f:return [list(map(int,r)) for r in csv.reader(f)]
    with cf.ThreadPoolExecutor(6) as pool: data=sum(pool.map(run,range(6)),[])
    assert len(data)==152
    assert len({tuple(r[:3]) for r in data})==152
    with (root/'clocks.json').open('x') as f:
        json.dump({f'{c}:{s}:{z}':v for c,s,z,*v in data},f,indent=1)
    print(len(data),sorted(set(tuple(r[3:]) for r in data)))
if __name__=='__main__':
    path=Path(sys.argv[1]).resolve()
    if len(sys.argv)==2:main(path)
    else:part(int(sys.argv[2]),path)
