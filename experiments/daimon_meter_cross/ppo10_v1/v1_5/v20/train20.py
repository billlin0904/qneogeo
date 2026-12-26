from policy20 import *
from torch.distributions import Categorical
import csv
from collections import defaultdict
def load_cases(folder):
    cases=defaultdict(dict)
    for f in sorted((ROOT/folder).glob('*.csv')):
        with f.open() as h:
            for z in csv.DictReader(h):
                k=tuple(z[x] for x in 'ch ex side lag gap src act ctx level first last multi'.split())
                cases[k][z['row'],z['col']]=float(z['utility'])
    assert len(set(k[:2] for k in cases))==51
    for k,v in cases.items():
        assert len(v)==16
        yield k,np.array([[v[a,c] for c in COLS] for a in ROWS])
def data():
    rng=np.random.default_rng(2088)
    for k,m in load_cases('train'):
        ch,ex,side,lag,g,src,a,ctx,lev,first,last,multi=k
        key,z=table(ch,ex,a,ctx,lev)
        # A prior and four discounted-history examples. Never include the realised column.
        for u in range(5):
            q=np.full(4,.25) if not u else rng.dirichlet(np.ones(4)*.8)*.75+.0625
            x=features(int(g),lev,int(first),int(last),int(multi),q,z['matrix'])
            yield (x,m,q)
def main():
    t.set_num_threads(1);t.manual_seed(202098)
    x,m,q=[t.tensor(np.asarray(v),dtype=t.float32) for v in zip(*data())]
    net=Policy();opt=t.optim.Adam(net.parameters(),lr=.0016)
    # Only sample one outcome from the empirical game for each decision.
    with (ROOT/'results/ppo.csv').open('w',newline='') as h:
        w=csv.writer(h);w.writerow('iter reward entropy actor critic cover ab heavy ab_throw'.split())
        for step in range(1,141):
            i=t.randint(len(x),(2048,))
            with t.no_grad():
                z,v=net(x[i]);p=Categorical(logits=z);a=p.sample()
                c=Categorical(probs=q[i]).sample()
                ret=(m[i,a,c]-.5)*10
                old=p.log_prob(a)
                adv=ret-v;adv=(adv-adv.mean())/(adv.std()+1e-6)
            for _ in range(4):
                for j in t.randperm(len(i)).split(512):
                    z,v=net(x[i[j]]);p=Categorical(logits=z)
                    ratio=(p.log_prob(a[j])-old[j]).exp()
                    actor=-t.minimum(ratio*adv[j],ratio.clamp(.8,1.2)*adv[j]).mean()
                    critic=(ret[j]-v).square().mean()
                    loss=actor+.5*critic-.025*p.entropy().mean()
                    assert t.isfinite(loss)
                    opt.zero_grad();loss.backward();nn.utils.clip_grad_norm_(net.parameters(),.5);opt.step()
            w.writerow([step,float(ret.mean()),p.entropy().mean().item(),actor.item(),critic.item(),*a.bincount(minlength=4).tolist()])
    t.save(dict(model=net.state_dict(),source=hashlib.sha256((ROOT/'game20.json').read_bytes()).hexdigest(),seed=202098,steps=140),ROOT/'ppo20.pt')
    print('contexts',len(x)//5,'weights',sum(p.numel() for p in net.parameters()),'last samples',a.bincount(minlength=4).tolist())
if __name__=='__main__':main()
