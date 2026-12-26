"""One decision until impact. On-policy PPO with paired branch rewards."""
import csv,hashlib
from policy19 import *
from torch.distributions import Categorical
R=B19/'results'
def cases():
    for group in ('trainset','extra'):
        files=sorted(R.glob(group+'-*.csv'))
        assert len(files)==51
        for path in files:
            with path.open() as f:
                it=csv.DictReader(f)
                for row in it:
                    assert int(row['opt'])==0 and int(row['lag'])<125
                    if not int(row['tick']):continue
                    rows=[row]+[next(it) for _ in range(5)]
                    assert all(int(d['opt'])==a and all(row[k]==d[k] for k in list(row)[:24]) for a,d in enumerate(rows))
                    yield [float(row[k]) for k in FIELDS],rows
def main():
    t.set_num_threads(1);t.manual_seed(19098)
    data=list(cases())
    x=t.tensor([a for a,b in data])
    reward=t.tensor([[dict(hurt=-1.,block=1.,none=0.,other=-.1)[v['result']]-.10*(i!=0) for i,v in enumerate(b)] for a,b in data])
    # Give successful rescues additional exposure while retaining front-side errors.
    rescued=(reward[:,0]<0)&(reward.max(1).values>0)
    informative=(reward.max(1).values-reward.min(1).values)>.25
    weights=1.+informative.float()+3*rescued.float()
    net=Clock()
    net.mean.copy_(x.mean(0));net.std.copy_(x.std(0).clamp(min=.1))
    opt=t.optim.Adam(net.parameters(),lr=.002)
    print(len(data),'cues',int(rescued.sum()),'rescuable',sum(p.numel() for p in net.parameters()),'parameters')
    with (R/'training.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow('iter mean_return entropy keep now wait1 wait2 wait3 wait4 saved lost'.split())
        for step in range(1,161):
            sel=t.multinomial(weights,4096,True)
            with t.no_grad():
                logits,value=net(x[sel]);dist=Categorical(logits=logits)
                act=dist.sample();old=dist.log_prob(act);ret=reward[sel,act]
                adv=ret-value;adv=(adv-adv.mean())/(adv.std()+1.e-6)
            for _ in range(4):
                for ix in t.randperm(len(sel)).split(512):
                    z,v=net(x[sel[ix]])
                    pi=Categorical(logits=z);ratio=(pi.log_prob(act[ix])-old[ix]).exp()
                    a=adv[ix]
                    loss=-t.minimum(ratio*a,ratio.clamp(.8,1.2)*a).mean()+.5*(ret[ix]-v).square().mean()-.015*pi.entropy().mean()
                    opt.zero_grad();loss.backward();nn.utils.clip_grad_norm_(net.parameters(),.5);opt.step()
            with t.no_grad():
                pred=net(x)[0].argmax(-1);after=reward[t.arange(len(x)),pred]
                saved=int(((reward[:,0]<0)&(after>0)).sum())
                lost=int(((reward[:,0]>0)&(after<-.5)).sum())
                w.writerow([step,float(ret.mean()),float(dist.entropy().mean()),*pred.bincount(minlength=6).tolist(),saved,lost])
                if step%40==0:print(step,saved,lost,pred.bincount(minlength=6))
    t.save(net.state_dict(),B19/'timing19.pt')
    print('sha256',hashlib.sha256((B19/'timing19.pt').read_bytes()).hexdigest())
if __name__=='__main__':main()
