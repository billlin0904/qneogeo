"""Cached short-horizon PPO, actions and response sampled afresh at each update."""
from policy17 import *
import csv
def sample_set(seed,reps):
    rng=np.random.default_rng(seed)
    xs=[];resp=[];rewards=[]
    for cfg in table().values():
        for stock in (0,1):
            spec=cfg[str(stock)]
            raw=np.asarray(spec['raw'])
            for _ in range(reps):
                latent=rng.dirichlet(np.full(len(COLS),.55))
                n=np.zeros(len(COLS))
                for j in rng.choice(len(COLS),rng.integers(0,14),p=latent):
                    n*=.85;n[j]+=1
                q=(n+.5)/(n.sum()+.5*len(n))
                xs.append(encode(spec,stock,q));resp.append(latent)
                rewards.append(3*(raw[rng.integers(2)]-.5))
    return [t.from_numpy(np.asarray(x,dtype=np.float32)) for x in (xs,resp,rewards)]
def train():
    seed=170981;t.set_num_threads(1);t.manual_seed(seed)
    x,q,pay=sample_set(seed,96)
    vx,vq,vy=sample_set(seed+1,20)
    net=Agent()
    opt=t.optim.Adam(net.parameters(),lr=.0013)
    @t.no_grad()
    def proxy():return float(((vy*vq[:,None,:]).sum(-1)*net(vx)[0].probs).sum(-1).mean()/3+.5)
    start=proxy()
    with (B/'results'/'ppo.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['update','reward','entropy','proxy'])
        for k in range(120):
            idx=t.randint(len(x),(1536,))
            with t.no_grad():
                col=t.multinomial(q[idx],1).flatten()
                dist,v=net(x[idx]);a=dist.sample();old=dist.log_prob(a)
                reward=pay[idx,a,col];adv=reward-v
                adv=(adv-adv.mean())/(adv.std()+1e-6)
            for _ in range(4):
                for j in t.randperm(len(idx)).split(384):
                    pi,v=net(x[idx[j]])
                    ratios=(pi.log_prob(a[j])-old[j]).exp()
                    objective=t.minimum(ratios*adv[j],ratios.clamp(.8,1.2)*adv[j])
                    loss=-objective.mean()+.5*(v-reward[j]).square().mean()-.035*pi.entropy().mean()
                    assert t.isfinite(loss)
                    opt.zero_grad();loss.backward();nn.utils.clip_grad_norm_(net.parameters(),.5);opt.step()
            w.writerow([k+1,float(reward.mean()),float(dist.entropy().mean()),proxy()])
    end=proxy()
    assert end>start
    print('params',sum(z.numel() for z in net.parameters()),'proxy',start,end)
    t.save(dict(state=net.state_dict(),rows=ROWS,cols=COLS,seed=seed,proxy=[start,end]),B/'jump17.pt')
if __name__=='__main__':train()

