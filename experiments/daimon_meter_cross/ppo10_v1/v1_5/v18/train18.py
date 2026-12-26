"""Train a defensive PPO separately; keep the v1.7 combat heads frozen."""
from build18 import samples,aggregate,key,label
from policy18 import *
import csv
def dataset(rows,bank):
    xs=[];ys=[];levels=[]
    for z in rows:
        v=bank.get(key(z));y=label(z)
        if not v or not v['active'] or y=='unknown':continue
        for low in (0,1):
            xs.append(encode(v,int(z['stage']),int(z['dy']),int(z['gap_now']),low))
            # Both guards work on an upper. Prefer retaining the previous posture.
            ys.append([1 if low==0 else .75,1 if low==1 else .75] if y=='upper' else
                      [1,-1] if y=='mid' else [-1,1])
            levels.append(y)
    return t.tensor(xs,dtype=t.float32),t.tensor(ys,dtype=t.float32),levels
def train():
    t.set_num_threads(1);seed=180972;t.manual_seed(seed)
    rows=list(samples());left=[z for z in rows if z['side']=='0']
    bank=aggregate(left)
    x,y,levels=dataset(left,bank)
    vx,vy,vl=dataset([z for z in rows if z['side']=='1'],bank)
    net=Agent()
    opt=t.optim.Adam(net.parameters(),lr=.0025)
    @t.no_grad()
    def proxy():
        dist,_=net(vx)
        pred=dist.probs.argmax(1)
        reward=vy.gather(1,pred[:,None]).flatten()
        mandatory=vy.min(1).values<0
        return [float((dist.probs*vy).sum(1).mean()),int((reward[mandatory]>0).sum()),int(mandatory.sum()),int((reward==1).sum()),len(reward)]
    start=proxy()
    with (B/'results'/'ppo.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow('update reward entropy holdout_return forced_correct forced_n optimal n'.split())
        for k in range(110):
            ix=t.randint(len(x),(1536,))
            with t.no_grad():
                pi,value=net(x[ix]);a=pi.sample();old=pi.log_prob(a)
                reward=y[ix,a];adv=reward-value;adv=(adv-adv.mean())/(adv.std()+1e-6)
            for _ in range(4):
                for b in t.randperm(len(ix)).split(384):
                    prob,v=net(x[ix[b]])
                    ratio=(prob.log_prob(a[b])-old[b]).exp()
                    clip=t.minimum(ratio*adv[b],ratio.clamp(.8,1.2)*adv[b])
                    loss=-clip.mean()+.5*(v-reward[b]).square().mean()-.015*prob.entropy().mean()
                    assert t.isfinite(loss)
                    opt.zero_grad();loss.backward();nn.utils.clip_grad_norm_(net.parameters(),.5);opt.step()
            w.writerow([k+1,float(reward.mean()),float(pi.entropy().mean()),*proxy()])
    end=proxy()
    assert end[0]>start[0] and end[1]/end[2]>.95
    meta=dict(seed=seed,train=len(x),params=sum(w.numel() for w in net.parameters()),start=start,end=end,
              table=hashlib.sha256((B/'defense18.json').read_bytes()).hexdigest())
    print(meta)
    t.save(dict(state=net.state_dict(),**meta),B/'guard18.pt')
    (B/'results'/'training.json').write_text(json.dumps(meta,indent=2))
if __name__=='__main__':train()
