"""Synchronous option PPO, one FBNeo per worker. Parent is the only optimizer."""
from strategy import *
from branches import setup,wake,defend
import csv, time, multiprocessing as mp, traceback, os
SEED=981603
WORKERS=8
STEPS=32
UPDATES=80

def draw(p,u):
    c=np.cumsum(p,dtype=np.float64)
    return int(np.searchsorted(c/c[-1],u,side='right'))

def segment(driver,net,rng):
    ob=driver.observe()
    prob,val=predict(net,ob)
    u=rng.random()
    i=draw(prob,u)
    info=driver.last_game
    if info:info['changed']=int(draw(prob-driver.delta,u)!=i)
    f=driver.frames
    m=driver.m
    h0,p0=m.sample()[:2]
    k=driver.choose(i);peak=0
    while True:
        done=driver.tick(k)
        peak=max(peak,bcd(m.r[m.them+0x1b1]))
        if done:break
        if driver.frames>8500:raise RuntimeError('unresolved CPU round')
        k=driver.poll()
        if k is None:break
    h,p=m.sample()[:2]
    span=driver.frames-f
    rew=((p0-p)-(h0-h))/33.+(int(h>p)-int(h<p))*float(done)
    return (*ob,i,float(np.log(prob[i])),val,rew,0. if done else .997**(span/8)),done,span,peak,info

def drills(m,book,worker):
    """Collect causal histories for one-step exercises. Reward comes only from
    a measured branch with identical opening, move AND opponent response."""
    samples={}
    cpu=(0,27,2,0)[worker//2]
    side=worker%2
    with (book.folder/'grid/branches.csv').open() as f:
        for r in csv.DictReader(f):
            if int(r['cpu'])==cpu and int(r['side'])==side and r['response']!='hitguard':
                samples.setdefault(r['context'],{}).setdefault(r['response'],{})[r['action']]=int(r['net'])
    result=[]
    for wall in (0,1):
        for bar in (0,1):
            for z,back in zip(ZONES,(0,25,40,55,0)):
                setup(m,cpu,side,wall,back,bar)
                d=Driver(m,book)
                if z=='wake':
                    # Use the production driver for the actual normal knockdown.
                    k=d.choose(INDEX['sweep'])
                    for _ in range(53):
                        assert not d.tick(k)
                        k=d.poll()
                    assert k is None and d.wake
                x,legal,prior=d.observe()
                key=table_key(z,wall,bar)
                assert d.ctx==key,(key,d.ctx,m.sample())
                pay=samples[key]
                import hashlib
                assert reference[key]==hashlib.sha256(bytes(m.r)).hexdigest(),key
                restrict=np.zeros(N,bool)
                restrict[book.tables[key]['ix']]=True
                ob=(x,legal & restrict,prior)
                assert not prior[~ob[1]].any()
                result.append((key,ob,pay))
    return result

def worker(pipe,folder,j):
    global reference
    try:
        torch.set_num_threads(1)
        net=Model().eval()
        book=Book(folder)
        rng=np.random.default_rng(SEED+j+1)
        drill_rng=np.random.default_rng(SEED+100+j)
        root=folder/'model'
        with Match() as m,(root/f'steps-{j}.csv').open('x',newline='') as f,(root/f'rounds-{j}.csv').open('x',newline='') as g,(root/f'drill-{j}.csv').open('x',newline='') as hf:
            events=csv.writer(f);episodes=csv.writer(g);log=csv.writer(hf)
            events.writerow('update round frame action p duration reward peak hp foe updates game'.split())
            episodes.writerow('round cpu side lag frames hp foe outcome observations'.split())
            log.writerow('update context response action p net'.split())
            reference={}
            with (folder/'grid/branches.csv').open() as b:
                for r in csv.DictReader(b):
                    if int(r['cpu'])==(0,27,2,0)[j//2] and int(r['side'])==j%2:reference[r['context']]=r['state']
            bank=drills(m,book,j)
            d=None;ep=0
            while True:
                task=pipe.recv()
                if task is None:break
                it,weights=task
                net.load_state_dict({k:torch.from_numpy(v) for k,v in weights.items()})
                batch=[];frames=0;ends=[]
                for step in range(STEPS):
                    if d is None:
                        pos=ep*WORKERS+j
                        # Cycle all 38 fighters on both sides before changing lags.
                        cpu=(pos*17+2)%38
                        side=(pos//38)%2;lag=110+(pos//76)%4
                        if (cpu,side)==(37,1):lag=148
                        m.opening(cpu,side,lag)
                        d=Driver(m,book)
                        while (k:=d.poll()) is not None:
                            assert not d.tick(k) and d.frames<200
                        ep+=1
                    t=d.frames
                    row,done,span,peak,info=segment(d,net,rng)
                    batch.append(row);frames+=span
                    h,p=m.sample()[:2]
                    events.writerow([it,ep,t,d.name,round(float(np.exp(row[4])),7),span,round(row[6],5),peak,h,p,d.updates,json.dumps(info,separators=(',',':'))])
                    if done:
                        score=int(h>p)-int(h<p)
                        ends.append(score)
                        episodes.writerow([ep,cpu,side,lag,d.frames,h,p,'W' if h>p else 'L' if h<p else 'D',d.updates])
                        d=None
                # Never propagate GAE into a different worker, a reset, or a one-step drill.
                vn=0. if d is None else predict(net,d.observe())[1]
                gae=0.;advs=[]
                for *_,v,r,gamma in reversed(batch):
                    gae=r+gamma*(vn+.95*gae)-v
                    advs.append(gae);vn=v
                advs.reverse()
                for idx in [(it*4+j+o)%len(bank) for o in range(4)]:
                    context,ob,table=bank[idx]
                    p,v=predict(net,ob)
                    a=draw(p,drill_rng.random())
                    col=drill_rng.choice(sorted(table))
                    net_hp=table[col][NAMES[a]]
                    reward=net_hp/33.
                    batch.append((*ob,a,float(np.log(p[a])),v,reward,0.))
                    advs.append(reward-v)
                    log.writerow([it,context,col,NAMES[a],float(p[a]),net_hp])
                f.flush();g.flush();hf.flush()
                pipe.send((batch,advs,ends,frames))
    except BaseException:
        pipe.send(traceback.format_exc())
        raise
    finally:pipe.close()

def coverage(x,legal,probs):
    """Train on entry opportunities, never reward a whiff or spending a stock."""
    last=x[:,-1]
    target=(last[:,3].abs()<=.09)&(last[:,20:24].sum(-1)==0)
    close=(last[:,0]<=.26)&target
    pressure=(last[:,0]>=.44)&(last[:,0]<=.59)&target
    bar=last[:,6]>.5
    def shortfall(names,window,floor):
        ix=[INDEX[n] for n in names]
        mass=probs[:,ix].sum(-1)
        valid=window & legal[:,ix].any(-1)
        return torch.where(valid,(np.log(floor)-mass.clamp_min(1e-8).log()).relu(),0.)
    return (shortfall(['sweep'],close,.22)
            +shortfall(['seal','low_seal','wall_seal','direct','lights_seal'],close&bar,.37)
            +shortfall(['jc_seal','jc_low_seal','link_2A_direct','link_2C_A','link_2C6A_A',
                        'link_5C_A','jc_formation_d'],pressure&bar,.27)).mean()

def optimize(net,opt,rows,advs,refine=False):
    x,legal,prior=[torch.from_numpy(np.stack(v)) for v in list(zip(*rows))[:3]]
    idx=torch.tensor([r[3] for r in rows]);old=torch.tensor([r[4] for r in rows])
    assert legal[torch.arange(len(rows)),idx].all()
    gae=torch.tensor(advs,dtype=torch.float32)
    targets=gae+torch.tensor([r[5] for r in rows])
    adv=(gae-gae.mean())/(gae.std()+1e-6)
    with torch.no_grad():
        p,_=net(x,legal,prior)
        assert torch.allclose(p[torch.arange(len(rows)),idx],old.exp(),atol=2e-6)
    for _ in range(4):
        for ix in torch.randperm(len(rows)).split(72):
            probs,v=net(x[ix],legal[ix],prior[ix])
            dist=torch.distributions.Categorical(probs=probs)
            ratio=(dist.log_prob(idx[ix])-old[ix]).exp()
            sur=torch.minimum(ratio*adv[ix],ratio.clamp(.8,1.2)*adv[ix])
            entropy=dist.entropy().mean()
            loss=-sur.mean()+.45*(v-targets[ix]).square().mean()-.013*entropy
            if refine:loss=loss+.20*coverage(x[ix],legal[ix],probs)
            assert torch.isfinite(loss)
            opt.zero_grad();loss.backward()
            nn.utils.clip_grad_norm_(net.parameters(),.6,error_if_nonfinite=True)
            opt.step()
    return float(entropy.detach()),float(loss.detach())

def train(folder,parent=None):
    torch.manual_seed(SEED);torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    net=Model(True);root=folder/'model'
    if parent is not None:
        prev,_=load(parent)
        net.load_state_dict(prev.state_dict())
    root.mkdir()
    opt=torch.optim.AdamW(net.parameters(),lr=.00035 if parent else .0006,weight_decay=.001)
    stamps=hashes(folder)
    def save(name,it):
        with (root/(name+'.pt')).open('xb') as f:
            torch.save(dict(model=net.state_dict(),iter=it,seed=SEED,actions=NAMES,hashes=stamps,
                       old=digest((parent or ROOT/'runs/v01')/'model/chizuru_ppo.pt'),train=digest(Path(__file__))),f)
    save('initial',0)
    ctx=mp.get_context('spawn');workers=[];pipes=[]
    start=time.monotonic()
    try:
        for i in range(WORKERS):
            a,b=ctx.Pipe()
            p=ctx.Process(target=worker,args=(b,folder,i))
            p.start();b.close();pipes.append(a);workers.append(p)
        with (root/'training.csv').open('x',newline='') as f:
            stats=csv.writer(f)
            stats.writerow('update decisions drills frames completed wins entropy loss seconds'.split())
            frames=completed=wins=0
            for it in range(1,UPDATES+1):
                state={k:v.numpy() for k,v in net.state_dict().items()}
                for pipe in pipes:pipe.send((it,state))
                rows=[];advs=[]
                for pipe in pipes:
                    if not pipe.poll(240):raise RuntimeError('worker timeout')
                    msg=pipe.recv()
                    if isinstance(msg,str):raise RuntimeError(msg)
                    data,adv,ends,span=msg
                    rows.extend(data);advs.extend(adv)
                    frames+=span;completed+=len(ends);wins+=ends.count(1)
                entropy,loss=optimize(net,opt,rows,advs,parent is not None)
                row=[it,STEPS*WORKERS*it,4*WORKERS*it,frames,completed,wins,entropy,loss,round(time.monotonic()-start,1)]
                stats.writerow(row);f.flush()
                print(*row,flush=True)
                if it%16==0:save(f'epoch_{it}',it)
        assert hashes(folder)==stamps
        save('chizuru_ppo',it)
    finally:
        for pipe in pipes:
            try:pipe.send(None)
            except (BrokenPipeError,EOFError,OSError):pass
        for p in workers:
            p.join(10)
            if p.is_alive():p.terminate()
if __name__=='__main__':
    train(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve() if len(sys.argv)>2 else None)
