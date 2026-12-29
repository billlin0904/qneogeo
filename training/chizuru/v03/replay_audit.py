"""Replay each recorded decision with the stored checkpoint, without intervening."""
import csv,sys,json,hashlib,subprocess,concurrent.futures
from collections import Counter
from strategy import *
from train_ppo import draw
def read(path):
    with path.open() as f:return list(csv.DictReader(f))
def worker(folder,i):
    torch.set_num_threads(1)
    net,book=load(folder)
    dest=folder/'audit'
    source=folder/'eval_new'
    games=read(source/f'{i}.csv')
    records=iter(read(source/f'decisions-{i}.csv'))
    with Match() as m,(dest/f'{i}.csv').open('x',newline='') as f:
        out=csv.writer(f)
        out.writerow('cpu side frame action start_gap end_gap frames foe_act end_act dealt taken peak spent wake sweep_result cancelled'.split())
        for game in games:
            cpu,side,lag,seed=[int(game[j]) for j in ('cpu','side','lag','seed')]
            rng=np.random.default_rng(seed)
            m.opening(cpu,side,lag)
            assert hashlib.sha256(bytes(m.r)).hexdigest()==game['opening']
            d=Driver(m,book)
            k=d.poll()
            while k is not None:
                assert not d.tick(k)
                k=d.poll()
            while True:
                ref=next(records)
                p,_=predict(net,d.observe())
                u=rng.random()
                a=draw(p,u)
                name=NAMES[a]
                frame=d.frames
                assert [int(ref[j]) for j in ('cpu','side','frame')]==[cpu,side,frame]
                assert ref['option']==name and abs(float(ref['prob'])-p[a])<1e-6
                assert json.loads(ref['prior'])==d.last_game
                h,b,_,y,g,*_=m.sample()
                k=d.choose(a)
                opt=d.current
                peak=spent=hit=0
                snapshot=None
                while True:
                    prev=m.sample()
                    done=d.tick(k)
                    h1,b1,x1,y1,g1,q1,bar,*_=m.sample()
                    if prev[1]>b1 and q1:
                        peak=max(peak,q1)
                        if x1==115:hit=1
                    spent+=max(0,prev[6]-bar)
                    if d.frames-frame==53:snapshot=(x1,y1,g1)
                    if done:break
                    k=d.poll()
                    if k is None:break
                    assert d.frames<=8500
                reason=''
                if name=='sweep':
                    if d.wake:reason='wake'
                    elif done:reason='end'
                    elif not hit:reason='blocked' if opt.blocked else 'no_confirm'
                    elif opt.cancelled:reason='cancelled'
                    elif not snapshot:reason='early_exit'
                    elif snapshot[1]!=307:reason='not_normal_knockdown'
                    elif snapshot[0]!=0:reason='self_busy'
                    elif snapshot[2]>100:reason='far'
                    else:reason='other'
                out.writerow([cpu,side,frame,name,g,g1,d.frames-frame,y,y1,b-b1,h-h1,peak,spent,d.wake,reason,int(opt.cancelled)])
                if done:break
            assert [h1,b1,d.frames,d.updates]==[int(game[x]) for x in ('own','foe','frames','observed')]
        assert next(records,None) is None
def main(folder):
    dest=folder/'audit'
    dest.mkdir()
    def run(i):
        with (dest/f'{i}.log').open('xb') as log:
            subprocess.run([sys.executable,'-B',__file__,str(folder),str(i)],stdout=log,stderr=subprocess.STDOUT,check=True)
        return read(dest/f'{i}.csv')
    with concurrent.futures.ThreadPoolExecutor(6) as pool:data=sum(pool.map(run,range(6)),[])
    assert len({(r['cpu'],r['side']) for r in data})==76
    with (dest/'outcomes.csv').open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]))
        w.writeheader();w.writerows(data)
    print(len(data),Counter(r['sweep_result'] for r in data if r['action']=='sweep'))
if __name__=='__main__':
    path=Path(sys.argv[1]).resolve()
    if len(sys.argv)>2:worker(path,int(sys.argv[2]))
    else:main(path)
