"""On-policy option PPO. One emulator per trainer. No loading previous character weights."""
from policy import *
import csv,time,sys
GAME_SEED=981503
OPPONENTS=[2,0,15,27,20,11,1,24,36,8,21,32]
def train(dest,iterations):
    verified=catalogue(dest.parent/'check')
    dest.mkdir(exist_ok=False)
    torch.manual_seed(GAME_SEED);torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    net=Net()
    optim=torch.optim.AdamW(net.parameters(),lr=0.00065,weight_decay=0.001)
    def write_model(label,it):
        with (dest/(label+'.pt')).open('xb') as f:
            torch.save(dict(model=net.state_dict(),iter=it,seed=GAME_SEED,actions=NAMES,
                      table=digest(dest.parent/'check'/'verified.json'),policy=digest(ROOT/'policy.py')),f)
    write_model('initial',0)
    start=time.monotonic()
    with Match() as m,(dest/'training.csv').open('x',newline='') as f,(dest/'episodes.csv').open('x',newline='') as ef,(dest/'decisions.csv').open('x',newline='') as df:
        stats=csv.writer(f);episodes=csv.writer(ef);choices_log=csv.writer(df)
        stats.writerow('update steps frames episodes wins entropy loss reward seconds'.split())
        episodes.writerow('episode cpu side lag frames hp enemy_hp outcome damage taken'.split())
        choices_log.writerow('episode frame option probability value span reward hp opp combo'.split())
        cache={}
        ep=frames=wins=0
        driver=None
        for it in range(iterations):
            batch=[]
            for _ in range(256):
                if driver is None:
                    cpu=OPPONENTS[ep%len(OPPONENTS)]
                    side=(ep//len(OPPONENTS))%2
                    lag=110+(ep//(len(OPPONENTS)*2))%4
                    spec=cpu,side,lag
                    if spec not in cache:
                        m.opening(cpu,side,lag)
                        cache[spec]=m.dir/f'open-{cpu}-{side}-{lag}.state'
                        m.c.save(cache[spec])
                    else:
                        m.c.load(cache[spec])
                        m.side=side;m.me=0x8100+512*side;m.them=0x8300-512*side
                        m.check(cpu)
                    driver=Driver(m,verified)
                    while (k:=driver.poll()) is not None:
                        assert not driver.tick(k)
                        assert driver.frames<200
                    ep+=1
                obs=driver.observe()
                i,logp,val,_=infer(net,obs)
                a,b=driver.frames,m.gap()
                h0,p0=m.sample()[:2]
                key=driver.choose(i)
                maxhit=0
                while True:
                    done=driver.tick(key)
                    maxhit=max(maxhit,bcd(m.r[m.them+0x1b1]))
                    if done:break
                    if driver.frames>8500:raise RuntimeError('unresolved round')
                    key=driver.poll()
                    if key is None:break
                h,p=m.sample()[:2]
                span=driver.frames-a
                frames+=span
                # Net HP swing and round result; no reward for merely pressing a super.
                reward=((p0-p)-(h0-h))/33.0 + (int(h>p)-int(h<p))*float(done)
                choices_log.writerow([ep,a,NAMES[i],round(float(np.exp(logp)),6),round(val,6),span,round(reward,5),h,p,maxhit])
                batch.append((obs,i,logp,val,reward,0. if done else .997**(span/8)))
                if done:
                    episodes.writerow([ep,cpu,side,lag,driver.frames,h,p,'W' if h>p else 'L' if h<p else 'D',104-p,104-h])
                    wins+=int(h>p)
                    driver=None
            vnext=0. if driver is None else infer(net,driver.observe(),False)[2]
            gae=0.;adv=[]
            for ob,i,lp,v,rew,g in reversed(batch):
                gae=rew+g*vnext-v+g*.95*gae
                adv.append(gae);vnext=v
            gae=torch.tensor(adv[::-1],dtype=torch.float32)
            target=gae+torch.tensor([r[3] for r in batch])
            adv=(gae-gae.mean())/(gae.std()+1e-6)
            x=torch.from_numpy(np.stack([r[0][0] for r in batch]))
            legal=torch.from_numpy(np.stack([r[0][1] for r in batch]))
            idx=torch.tensor([r[1] for r in batch]);old=torch.tensor([r[2] for r in batch])
            assert legal[torch.arange(len(idx)),idx].all()
            for epoch in range(4):
                for ix in torch.randperm(len(batch)).split(64):
                    logits,value=net(x[ix],legal[ix])
                    dist=torch.distributions.Categorical(logits=logits)
                    ratio=(dist.log_prob(idx[ix])-old[ix]).exp()
                    sur=torch.minimum(ratio*adv[ix],ratio.clamp(.8,1.2)*adv[ix])
                    entropy=dist.entropy().mean()
                    loss=-sur.mean()+.45*(value-target[ix]).square().mean()-.013*entropy
                    assert torch.isfinite(loss)
                    optim.zero_grad();loss.backward();nn.utils.clip_grad_norm_(net.parameters(),.6);optim.step()
            stats.writerow([it+1,256*(it+1),frames,ep-int(driver is not None),wins,float(entropy),float(loss),sum(r[4] for r in batch),round(time.monotonic()-start,2)])
            f.flush();ef.flush();df.flush()
            if (it+1)%8==0:write_model(f'epoch_{it+1}',it+1)
            print('update',it+1,frames,ep,wins,round(time.monotonic()-start,1),flush=True)
    write_model('chizuru_ppo',iterations)
if __name__=='__main__':train(Path(sys.argv[1]),int(sys.argv[2]))
