"""Isolate the wake-up decision in the trained controller after a forced 2D.
Fixtures only. No network updates. Opponent holds one predetermined guard.
"""
import csv,sys,subprocess,concurrent.futures
from strategy import *
from calibrate import setup
from train_ppo import draw
from branches import defend

def run(folder,idx):
    torch.set_num_threads(1)
    net,book=load(folder)
    with Match() as m,(folder/'proof'/f'{idx}.csv').open('x',newline='') as log:
        out=csv.writer(log)
        out.writerow('cpu side wall stock seed clock gap response action prob damage peak spent abort'.split())
        for cpu in range(idx,38,6):
            for side in (0,1):
                for wall in (0,1):
                    stock=(side+wall+cpu)%2
                    seed=983800+cpu*4+side*2+wall
                    setup(m,cpu,side,wall,0,stock)
                    d=Driver(m,book)
                    k=d.choose(INDEX['sweep'])
                    for f in range(53):
                        assert not d.tick(k)
                        k=d.poll()
                    expected=book.clock[f'{cpu}:{side}:{wall}'][0]
                    assert k is None and d.wake==expected and d.wake>0
                    ob=d.observe()
                    assert d.ctx==table_key('wake',wall,stock)
                    p,_=predict(net,ob)
                    assert abs(float(p.sum())-1)<1e-5 and not p[~ob[1]].any()
                    first=draw(p,np.random.default_rng(seed).random())
                    assert NAMES[first].startswith('wake_')
                    face=m.face()
                    gap=m.gap()
                    start=m.sample()[1]
                    k=d.choose(first)
                    response='stand' if (cpu//2+side)%2 else 'low'
                    controls=defend(response,expected,'wake')
                    peak=0
                    active=True
                    for t in range(178):
                        m.step(k,flip(controls[t]) if m.face() else controls[t])
                        if m.sample()[1]<start:peak=max(peak,m.sample()[5])
                        if active:
                            k=d.current.next(m)
                            if k is None:active=False
                        if not active:k=guard(m)
                    out.writerow([cpu,side,wall,stock,seed,expected,gap,response,d.name,round(float(p[first]),6),
                                  start-m.sample()[1],peak,stock-m.sample()[6],int(d.current.cancelled)])
def main(folder):
    dest=folder/'proof'
    dest.mkdir()
    def one(i):
        with (dest/f'{i}.log').open('xb') as log:
            subprocess.run([sys.executable,'-B',__file__,str(folder),str(i)],stdout=log,stderr=subprocess.STDOUT,check=True)
        with (dest/f'{i}.csv').open() as f:return list(csv.DictReader(f))
    with concurrent.futures.ThreadPoolExecutor(6) as pool:records=sum(pool.map(one,range(6)),[])
    assert len({(r['cpu'],r['side'],r['wall']) for r in records})==len(records)==152
    with (dest/'wake.csv').open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]))
        w.writeheader();w.writerows(records)
    print('wake decisions',len(records))
if __name__=='__main__':
    path=Path(sys.argv[1]).resolve()
    if len(sys.argv)>2:run(path,int(sys.argv[2]))
    else:main(path)
