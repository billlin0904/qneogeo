"""Single-use paired Level 8 evaluation. Keep evaluation lags out of PPO."""
from moves import *
import policy as base
import csv, json, subprocess as sp, concurrent.futures as cf, numpy as np, torch
from lab import Match,digest
from collections import Counter

def load_model(folder,version):
    torch.set_num_threads(1)
    if version=='base':
        d=ROOT/'runs/v01'
        v=base.catalogue(d/'check')
        data=torch.load(d/'model/chizuru_ppo.pt',map_location='cpu',weights_only=True)
        assert data['actions']==base.NAMES and data['iter']==64
        assert data['policy']==digest(ROOT/'policy.py')
        net=base.Net()
        net.load_state_dict(data['model'])
        return net.eval(),lambda m:base.Driver(m,v),lambda d:base.infer(net,d.observe(),False)[3]
    from strategy import load,Driver,predict
    assert version in ('first','new')
    net,book=load(folder.parent/'v03' if version=='first' else folder)
    return net,lambda m:Driver(m,book),lambda d:predict(net,d.observe())[0]

def episode(m,start,prob,cpu,side,lag,writer,events):
    seed=982700+cpu*2+side+(lag-side-160)*100
    rng=np.random.default_rng(seed)
    m.opening(cpu,side,lag)
    fingerprint=__import__('hashlib').sha256(bytes(m.r)).hexdigest()
    d=start(m)
    cnt=Counter()
    peak=0
    old=-1;super_move=0;laststock=0;begin=0
    while True:
        k=d.poll()
        if k is None:
            begin=d.frames
            p=prob(d)
            u=rng.random()
            idx=np.searchsorted(np.cumsum(p,dtype='float64')/p.sum(dtype='float64'),u)
            k=d.choose(int(idx))
            cnt['choices']+=1
            cnt['wake']+=int(d.name.startswith('wake_'))
            cnt['nor']+=int(d.name.startswith('nor_'))
            cnt['delay']+=int(d.name.startswith('nor_') and '_22_' in d.name)
            cnt['jump_route']+=int(d.name.startswith(('jc_','link_')))
            g=getattr(d,'last_game',{})
            cnt['matrix']+=int(bool(g))
            cnt['adjusted']+=int(g.get('shift',0)>1e-7)
            if g:
                no_bayes=np.maximum(p-d.delta,0.)
                cnt['diverged']+=int(int(idx)!=np.searchsorted(np.cumsum(no_bayes,dtype='float64')/no_bayes.sum(dtype='float64'),u))
            writer.writerow([cpu,side,lag,d.frames,d.name,round(float(p[idx]),6),round(u,8),*m.sample()[:5],json.dumps(g,separators=(',',':'))])
        prev=hp(m.r,m.them)
        over=d.tick(k)
        a,b,x,y,dist,q,stock,*_=m.sample()
        if (x!=old and (x in (115,176,177,178,179,186,187,188,189) or 153<=x<=158)) or stock<laststock or b<prev:
            events.writerow([cpu,side,d.frames,begin,d.name,x,y,dist,a,b,prev-b,q,stock,max(0,laststock-stock)])
        laststock=stock
        if x!=old:
            if x in (176,177,186,187):
                cnt['casts']+=1
                super_move=1
            if x in (153,154,155,156,157,158) and not 153<=old<=158:cnt['tenzui']+=1
            old=x
        if prev>b and q:
            peak=max(peak,q)
            if x in (178,179,186,187,188,189) and super_move:
                cnt['super_hit']+=1;super_move=0
        if over:break
        if d.frames>8500:raise RuntimeError('timeout')
    return dict(cpu=cpu,side=side,lag=lag,seed=seed,opening=fingerprint,frames=d.frames,own=a,foe=b,
                outcome='W' if a>b else 'L' if a<b else 'D',peak=peak,**{k:cnt[k] for k in
                'choices jump_route nor delay tenzui wake casts super_hit matrix adjusted diverged'.split()},
                observed=getattr(d,'updates',0))
def shard(dest,folder,version,i,lag):
    net,start,prob=load_model(folder,version)
    with Match() as m,(dest/f'{i}.csv').open('x',newline='') as f,(dest/f'decisions-{i}.csv').open('x',newline='') as z,(dest/f'events-{i}.csv').open('x',newline='') as ev:
        events=csv.writer(ev)
        events.writerow('cpu side frame choice_frame option act enemy_act gap own foe damage combo stock spent'.split())
        w=None
        writer=csv.writer(z)
        writer.writerow('cpu side lag frame option prob quantile hp opp act enemy_act gap prior'.split())
        for cpu in range(i,38,6):
            for side in (0,1):
                r=episode(m,start,prob,cpu,side,lag+side,writer,events)
                if w is None:
                    w=csv.DictWriter(f,fieldnames=r.keys());w.writeheader()
                w.writerow(r);f.flush();z.flush()
def main(folder,version):
    dest=folder/('eval_'+version)
    lag=int(sys.argv[3]) if len(sys.argv)>3 else 160
    assert lag in (160,170)
    if version=='new' and not (folder/'model/chizuru_ppo.pt').is_file():
        raise FileNotFoundError('Wait for the final PPO checkpoint before evaluating')
    if len(sys.argv)>4:
        shard(dest,folder,version,int(sys.argv[4]),lag);return
    dest.mkdir()
    def one(i):
        with (dest/f'{i}.log').open('xb') as f:
            sp.run([sys.executable,'-B',__file__,str(folder),version,str(lag),str(i)],stdout=f,stderr=sp.STDOUT,check=True)
        with (dest/f'{i}.csv').open() as f:return list(csv.DictReader(f))
    with cf.ThreadPoolExecutor(6) as ex:data=sum(ex.map(one,range(6)),[])
    assert len({(r['cpu'],r['side']) for r in data})==len(data)==76
    with (dest/'games.csv').open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
    print(version,Counter(r['outcome'] for r in data))
if __name__=='__main__':main(Path(sys.argv[1]),sys.argv[2])
