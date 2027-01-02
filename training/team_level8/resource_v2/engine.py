"""Reuse the same local team player, reset each paired rollout identically."""
from shared import *
from actions_v2 import *
from probe_v2 import hits,load

def worker():
 # Iori's session writer normally expects unique round numbers. Branches
 # deliberately reuse a seed, so change only its telemetry directory.
 sys.argv[2]=sys.argv[3]
 sys.argv[1]=sys.argv[4]
 from controller import Iori,loop
 path=Path(sys.argv[2]);old=Iori.reset
 def reset(self,n):
  self.serial=getattr(self,'serial',0)+1
  self.path=path/f'session{self.serial}'
  return old(self,n)
 Iori.reset=reset
 loop()

def team_for(t,path,stack,w):
 a=t.Team.__new__(t.Team)
 a.workers={}
 if w==15:
  a.net,a.book=t.load(t.MODEL);t.enable(a.book);t.attach_cover(a.book)
 else:
  p=t.Worker.__new__(t.Worker)
  p.who=w;p.log=path/'worker.log'
  with p.log.open('xb') as err:
   p.p=sp.Popen([sys.executable,'-B','-u',__file__,'worker','0',str(path),str(w)],
            stdin=sp.PIPE,stdout=sp.PIPE,stderr=err,cwd=TEAM,creationflags=sp.CREATE_NO_WINDOW)
  stack.callback(p.close)
  assert p.read(5)==b'READY'
  a.workers[w]=p
 a.choices=a.heights=a.replies=stack.enter_context(open(os.devnull,'w',encoding='utf8'))
 return a

class Forced:
 def __init__(self,st,name,log):
  from response_game import Policy
  self.st=st;self.name=name;self.base=Policy(MATRIX,log)
 def enter(self,n):
  self.base.enter(n);self.begun=False;self.opt=None
 def next(self,m,f,locked=False,busy=False):
  if not self.begun:self.opt=Option(m,self.st,self.name);self.begun=True
  if self.opt:
   k=self.opt.next(m)
   if k is not None:
    self.move=self.opt;self.label='v2/'+self.name
    self.base.next(m,f,locked=True,busy=busy)
    return k
   self.opt=None
  k=self.base.next(m,f,locked=locked,busy=busy)
  self.move=self.base.move
  if k is not None:self.label=self.base.label
  return k

def terminal(m,t,st,limit=4000):
 h,q=m.sample()[:2]
 won,lost=int(h>=q),int(h<=q)
 if st['wins']+won>=st['targets'] or st['losses']+lost>=3:
  return dict(end='clear' if st['wins']+won>=st['targets'] and st['losses']+lost<3 else 'out',wait=0)
 for j in range(1,limit+1):
  m.step(0)
  if j>=156 and t.ready(m):
   assert m.r[0x8170]==ORDER[st['losses']+lost]
   return dict(end='handoff' if lost else 'next_cpu',wait=j,next_who=m.r[0x8170],
     next_foe=m.r[0x8370],next_hp=m.sample()[0],next_oh=m.sample()[1],next_s=m.sample()[6])
 raise RuntimeError(('missing handoff',st))
def simulate(t,m,team,st,name):
 from response_game import intent
 load(m,st)
 team.adapt=Forced(st,name,team.choices)
 team.enter(m,st['n'])
 mx=st['s'];cash=0;spent=[];obs=None;peak=0;fork=bytearray()
 win_keys={27:(160,161,167,168),2:(156,195,197),15:(176,177,182,186,187,194)}
 initial=hashlib.sha256(bytes(m.r)).hexdigest()
 for f in range(1,7201):
  k,tag=team.step(m);fork.extend(int(k).to_bytes(2,'little'))
  h,q,x,y,g,c,s,z,flag=m.sample()
  if obs is None and f<=32 and not m.r[m.them+0xe2]&96:
   if intent(y) and (y!=st['y'] or f>=8) and (intent(y)!='wait' or f>=8):obs=intent(y)
  if f<=80:peak=max(peak,c)
  if s<mx:
   spent.append([f,x,mx-s]);cash+=int(x in win_keys[st['who']])
  mx=s
  if min(h,q)==0 or m.r[0xa83a]==m.r[0xa83b]==0:break
 else:raise RuntimeError('round did not terminate')
 result=terminal(m,t,st)
 return dict(action=name,sha=initial,h=h,q=q,frames=f,stock=mx,spent=spent,super_count=cash,obs=obs,peak=peak,**result),fork

def go(job,states,dest):
 t=boot();w=states[0]['who'];path=dest/str(job);path.mkdir()
 before=time.monotonic()
 with ExitStack() as stack,(path/'rows.jsonl').open('x',encoding='utf8') as log:
  team=team_for(t,path,stack,w)
  m=stack.enter_context(t.Match(True))
  m.side,m.me,m.them=0,0x8100,0x8300;m.step(0)
  for j,st in enumerate(states):
   assert st['who']==w
   outcomes=[]
   for name in names(st):
    result,keys=simulate(t,m,team,st,name)
    padfile=path/f'{j}_{name}.u16';padfile.write_bytes(keys)
    outcomes.append(dict(**result,pad=padfile.relative_to(dest).as_posix()))
   assert len({a['sha'] for a in outcomes})==1
   print(json.dumps(dict(st=st,arms=outcomes)),file=log,flush=True)
   print(j,st['who'],st['ctx'],[a['frames'] for a in outcomes],round(time.monotonic()-before,2),flush=True)

def prepare():
 rows=read(REV/'forks/plan.json')
 rows=[r for r in rows if r['ctx']!='close']+hits()
 rng=random.Random(24561);rng.shuffle(rows)
 chosen=[];c=Counter()
 for st in rows:
  k=key(st);d=st['src'];fit=d in TRAIN
  if c[fit,k]>=(12 if fit else 3):continue
  c[fit,k]+=1
  chosen.append(dict(st,key=k,split='fit' if fit else 'check',**stage_at(d,st['n'])))
 return chosen
if __name__=='__main__':
 arg=sys.argv[1]
 if arg=='worker':worker()
 elif arg=='pilot':
  d=ROOT/'pilot';d.mkdir()
  plan=prepare();save(ROOT/'plan.json',plan)
  print(len(plan),Counter(x['key'] for x in plan),flush=True)
  for w in ORDER:command(__file__,['pilot_one',w],d/f'{w}.log')
 elif arg=='pilot_one':
  w=int(sys.argv[2]);plan=read(ROOT/'plan.json')
  states=[next(s for s in plan if s['who']==w and s['ctx']==k and s['split']=='fit') for k in ('confirm','defend')]
  go(w,states,ROOT/'pilot')
 elif arg=='job':
  job=sys.argv[2]
  go(job,read(ROOT/'schedule.json')[job],ROOT/'branches')

