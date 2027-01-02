"""Contextual (one-decision horizon) PPO. Offline clone results are the
environment. Draw fresh on-policy actions for every rollout, not labels."""
from meter_math import *
from fork_meter import dataset
import torch
import torch.nn as nn
from torch.distributions import Categorical

class ActorCritic(nn.Module):
 def __init__(self,n):
  super().__init__()
  self.trunk=nn.Sequential(nn.Linear(n,48),nn.Tanh(),nn.Linear(48,32),nn.Tanh())
  self.actor=nn.Linear(32,len(OPTIONS));self.value=nn.Linear(32,1)
  nn.init.orthogonal_(self.actor.weight,gain=.01);nn.init.zeros_(self.actor.bias)
 def forward(self,x,bias):
  z=self.trunk(x)
  return Categorical(logits=self.actor(z)+bias),self.value(z).squeeze(-1)

def restore(w):
 z=torch.load(OUT/f'agent{w}.pt',weights_only=True,map_location='cpu')
 assert z['matrix']==sha(OUT/'games.json')
 net=ActorCritic(z['n']);net.load_state_dict(z['net'])
 return net.eval()

def inputs(st,t,counts,net):
 x,b,q,prior,lam,ids=priors(st,t,counts)
 with torch.inference_mode():
  logits=net.actor(net.trunk(torch.from_numpy(x)))+torch.from_numpy(b)
  actor=logits.double().softmax(-1).numpy()[ids]
 mix,risk,scale=safe(t,prior,actor)
 return mix,dict(q=q.tolist(),prior=prior.tolist(),lam=lam,actor=actor.tolist(),
                 risk=risk,scale=scale,nash=t['p'].tolist(),prob=mix.tolist())

def train(w,data,tables):
 seed=60421+w;torch.manual_seed(seed);rng=np.random.default_rng(seed)
 entries=[z for z in data if z['st']['who']==w and z['st']['split']=='fit']
 check=[z for z in data if z['st']['who']==w and z['st']['split']=='check']
 # Draw synthetic histories independently of this state's actual future response.
 X=[];B=[];R=[]
 for z in entries:
  st=z['st'];t=tables[cell(st)]
  for i in range(12):
   counts=np.zeros(4)
   for idx in rng.choice(4,size=i,p=rng.dirichlet(np.ones(4))):
    counts*=GAMMA;counts[idx]+=1
   x,bias,q,_,_,_=priors(st,t,counts)
   rewards=np.zeros((5,len(OPTIONS)))
   for name,cells in z['trials'].items():rewards[:,OPTIONS.index(name)]=[r[0] for r in cells]
   # 60% real CPU branch and 40% posterior-weighted strategic columns.
   X.append(x);B.append(bias);R.append((rewards-rewards[:,0,None]).T@np.r_[.4*q,.6]/16.)
 x,b,r=[torch.tensor(np.asarray(a),dtype=torch.float32) for a in (X,B,R)]
 net=ActorCritic(x.shape[1])
 opt=torch.optim.Adam(net.parameters(),lr=.0012)
 log=[]
 for it in range(96):
  ix=torch.randint(len(x),(768,))
  with torch.no_grad():
   d,v=net(x[ix],b[ix]);act=d.sample();old=d.log_prob(act);ret=r[ix,act]
   adv=ret-v;adv=(adv-adv.mean())/(adv.std()+1e-7)
  for ep in range(4):
   for j in torch.randperm(len(ix)).split(256):
    cur,V=net(x[ix[j]],b[ix[j]])
    ratio=(cur.log_prob(act[j])-old[j]).exp()
    l=-torch.minimum(ratio*adv[j],ratio.clamp(.8,1.2)*adv[j]).mean()
    loss=l+.5*(V-ret[j]).square().mean()-.025*cur.entropy().mean()
    opt.zero_grad();loss.backward();nn.utils.clip_grad_norm_(net.parameters(),.5);opt.step()
  log.append([it,float(ret.mean()),float(loss.detach())])
 assert np.isfinite(log).all()
 with (OUT/f'agent{w}.pt').open('xb') as f:
  torch.save(dict(net=net.state_dict(),n=x.shape[1],matrix=sha(OUT/'games.json'),seed=seed),f)
 net=restore(w)
 vals=[]
 for z in check:
  st=z['st'];t=tables[cell(st)]
  p,info=inputs(st,t,np.zeros(4),net)
  returns=np.array([z['trials'][a][4][0] for a in t['actions']])
  vals.append([returns[0],t['p']@returns,np.array(info['actor'])@returns,p@returns])
 result=dict(who=w,seed=seed,fit=len(entries),check=len(check),params=sum(a.numel() for a in net.parameters()),
  baseline_nash_actor_safe=np.mean(vals,0).tolist(),updates=96,samples=96*768)
 print(result,flush=True);save(OUT/f'train{w}.json',dict(**result,history=log))
 return result
if __name__=='__main__':
 imports();torch.set_num_threads(1)
 data=dataset();tables=load_tables()
 save(OUT/'training.json',[train(w,data,tables) for w in ORDER])
