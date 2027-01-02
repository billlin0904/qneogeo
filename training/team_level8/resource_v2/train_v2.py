"""PPO on a one-decision fork table, with actual native CPU continuation returns."""
from long_games import *
import torch
import torch.nn as nn
from torch.distributions import Categorical

GAMMA=.85
EPS=.04
SEED=38429
class PlayerNet(nn.Module):
 def __init__(self,n):
  super().__init__()
  self.trunk=nn.Sequential(nn.Linear(n,32),nn.Tanh(),nn.Linear(32,16),nn.Tanh())
  self.policy=nn.Linear(16,len(MOVES))
  self.critic=nn.Linear(16,1)
  nn.init.orthogonal_(self.policy.weight,gain=.01)
  nn.init.zeros_(self.policy.bias)
 def forward(self,x,bias):
  z=self.trunk(x)
  return Categorical(logits=self.policy(z)+bias),self.critic(z).squeeze(-1)

def table_id(s):
 return key(s)+('/short' if s['who']==15 and s['ctx']=='confirm' and s['x']==97 else '')
def tables():
 T=read(ROOT/'games.json')['tables']
 for t in T.values():
  p,q,M=(np.array(t[k]) for k in ('p','q','M'))
  assert t['columns']==list(COLS)
  assert abs(sum(p)-1)<1e-8 and min(p)>=0 and max(M@q)-min(p@M)<1e-6
  t.update(p=p,M=M)
 return T

def priors(s,t,counts):
 from response_game import intent
 assert names(s)==t['actions']
 n=counts.sum()
 q=(counts+.5)/(n+2)
 lam=.45*n/(4+n)
 M,p=t['M'],t['p']
 proj=M@q;best=proj>=max(proj)-1.e-8
 prior=(1-lam)*p+lam*best/best.sum()
 ids=[MOVES.index(a) for a in t['actions']]
 b=np.full(len(MOVES),-1.e4,dtype='f')
 b[ids]=np.log(.45*prior+.55/len(ids))
 w=s['who'];hp=s['hp']/104;oh=s['oh']/104
 values=[hp,oh,s['g']/260,s['s']/CAP[w],s['s']==1,s['s']==CAP[w],
   s['os']/5,s['gauge']/128,s['ogauge']/128,s['activated'],s['omax'],
   s['edge']/260,s['clock']/60,s['guard']/128,s['left']/2,s['carry']/5,
   *[s['ctx']==c for c in ('defend','space','confirm')],
   *[s['x']==x for x in sorted(STARTERS[w])],
   *[intent(s['y'])==a for a in COLS],*q,lam,*np.exp(b)]
 return np.asarray(values,dtype='f'),b,q,prior,lam,ids

def decide(s,t,counts,net):
 x,b,q,prior,lam,ids=priors(s,t,counts)
 with torch.inference_mode():
  logits=net.policy(net.trunk(torch.from_numpy(x)))+torch.from_numpy(b)
  actor=logits.double().softmax(-1).numpy()[ids]
 raw=.45*prior+.55*actor
 p=t['p'];risk=max(0.,float(max((p-raw)@t['M'])))
 scale=min(1.,EPS/max(risk,1.e-12))
 prob=(p+scale*(raw-p)).clip(0);prob/=sum(prob)
 assert max((p-prob)@t['M'])<=EPS+1.e-7
 return prob,dict(q=q.tolist(),prior=prior.tolist(),lam=lam,nash=p.tolist(),actor=actor.tolist(),
                  risk=risk,scale=scale,prob=prob.tolist())
def restore(w):
 z=torch.load(ROOT/f'agent{w}.pt',map_location='cpu',weights_only=True)
 assert z['who']==w and z['hash']==sha(ROOT/'games.json') and z['moves']==MOVES
 model=PlayerNet(z['width']);model.load_state_dict(z['model'])
 return model.eval()
def train(w,data,T):
 fit=[r for r in data if r['st']['who']==w and r['st']['split']=='fit']
 val=[r for r in data if r['st']['who']==w and r['st']['split']=='check']
 seed=SEED+w
 torch.manual_seed(seed);rng=np.random.default_rng(seed)
 states=[];bias=[];rewards=[]
 for r in fit:
  s=r['st'];t=T[table_id(s)]
  actual=np.array([a['reward'] for a in r['arms']])
  for steps in range(12):
   c=np.zeros(4)
   for j in rng.choice(4,size=steps,p=rng.dirichlet(np.ones(4))):c*=GAMMA;c[j]+=1
   x,b,q,_,_,ids=priors(s,t,c)
   # Counterfactual differences remove variation from condition at entry.
   u=.8*actual+.2*(t['M']@q)
   R=np.zeros(len(MOVES));R[ids]=5*(u-u[0])
   states.append(x);bias.append(b);rewards.append(R)
 x,b,r=[torch.tensor(np.asarray(a),dtype=torch.float32) for a in (states,bias,rewards)]
 net=PlayerNet(x.shape[1]);opt=torch.optim.AdamW(net.parameters(),lr=.001,weight_decay=.02)
 journal=[]
 for it in range(96):
  ix=torch.randint(len(x),(768,))
  with torch.no_grad():
   d,v=net(x[ix],b[ix]);act=d.sample();old=d.log_prob(act);ret=r[ix,act]
   adv=ret-v;adv=(adv-adv.mean())/(adv.std()+1.e-7)
  for _ in range(4):
   for j in torch.randperm(len(ix)).split(256):
    dist,val_now=net(x[ix[j]],b[ix[j]])
    ratio=(dist.log_prob(act[j])-old[j]).exp()
    pg=torch.minimum(ratio*adv[j],ratio.clamp(.8,1.2)*adv[j])
    loss=-pg.mean()+.5*(val_now-ret[j]).square().mean()-.025*dist.entropy().mean()
    opt.zero_grad();loss.backward();nn.utils.clip_grad_norm_(net.parameters(),.5);opt.step()
  if not torch.isfinite(loss):raise ValueError('PPO loss')
  journal.append([it,ret.mean().item(),loss.item(),dist.entropy().mean().item()])
 with (ROOT/f'agent{w}.pt').open('xb') as f:
  torch.save(dict(who=w,width=x.shape[1],model=net.state_dict(),seed=seed,moves=MOVES,hash=sha(ROOT/'games.json')),f)
 net=restore(w)
 scores=[]
 for z in val:
  s=z['st'];t=T[table_id(s)]
  prob,info=decide(s,t,np.zeros(4),net)
  u=np.array([a['reward'] for a in z['arms']])
  scores.append(dict(src=s['src'],frame=s['frame'],key=key(s),policy=float(prob@u),nashU=float(t['p']@u),save=u[0],**info))
 stats=dict(who=w,seed=seed,fit=len(fit),check=len(val),parameters=sum(p.numel() for p in net.parameters()),width=x.shape[1])
 print(stats,np.mean([[z[k] for k in ('policy','nashU','save')] for z in scores],0))
 save(ROOT/f'ppo{w}.json',dict(**stats,updates=journal,validation=scores))
if __name__=='__main__':
 boot()
 torch.use_deterministic_algorithms(True)
 data=rows();T=tables()
 for w in ORDER:train(w,data,T)
