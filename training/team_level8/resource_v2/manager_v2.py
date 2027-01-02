"""Runtime adapter for the long-horizon resource game. Never writes RAM."""
from train_v2 import *
from response_game import Policy,intent
class Manager:
 def __init__(self,source,log):
  self.base=Policy(source,log)
  self.tables=tables()
  self.models={w:restore(w) for w in ORDER}
  self.counts={}
  self.log=Path(log.name).with_name('meter.jsonl').open('x',encoding='utf8',buffering=1)
 def enter(self,n):
  self.base.enter(n);self.round=n;self.last=-100
  self.move=self.option=None;self.block=False;self.prev=None
  self.rng=np.random.default_rng(12803+n)
  self.pending=[];self.far=False;self.ready=0;self.last_block=-100
  for c in self.counts.values():c*=.5
 def note(self,f,event,**info):
  print(json.dumps(dict(n=self.round,f=f,event=event,**info)),file=self.log)
 def observe(self,m,f,y):
  pending=[]
  for w,ctx,start,old in self.pending:
   if f-start>32:continue
   reply=intent(y)
   if (not m.r[m.them+0xe2]&96 and reply and (y!=old or f-start>=8)
         and (reply!='wait' or f-start>=8)):
    c=self.counts[w,ctx]
    c*=GAMMA;c[COLS.index(reply)]+=1
    self.note(f,'observe',who=w,ctx=ctx,start=start,reply=reply,counts=c.tolist())
   else:pending.append((w,ctx,start,old))
  self.pending=pending
 def choose(self,m,f,ctx):
  s=state(m,ctx);w=s['who'];tid=table_id(s);t=self.tables[tid]
  counts=self.counts.setdefault((w,ctx),np.zeros(4))
  prob,info=decide(s,t,counts,self.models[w])
  u=float(self.rng.random());i=min(len(prob)-1,int(np.searchsorted(np.cumsum(prob),u,side='right')))
  name=t['actions'][i]
  self.note(f,'choice',key=tid,st=s,name=name,u=u,counts=counts.tolist(),**info)
  self.pending=[z for z in self.pending if z[:2]!=(w,ctx)]
  self.pending.append((w,ctx,f,s['y']))
  self.option=Option(m,s,name)
  self.label='meter2/'+name
 def execute(self,m,f):
  opt=self.option
  if opt is None:return
  k=opt.next(m)
  if k is None:
   self.option=None
   if opt.gate is not None:self.note(f,'follow',name=opt.name,confirmed=opt.confirmed,tick=opt.tick)
   return
  self.move=opt
  self.base.next(m,f,locked=True,busy=True)
  return k
 def next(self,m,f,locked=False,busy=False):
  h,q,x,y,g,c,s,z,flag=m.sample()
  self.observe(m,f,y)
  first=hit(m,self.prev);self.prev=q
  block=guard(m);start=block and not self.block;self.block=block
  # A neutral spacing episode is a single decision. Repeated draws while
  # standing still would guarantee spending even if P(ABC) was nearly zero.
  if g<128:self.far=False
  k=self.execute(m,f)
  if k is not None:return k
  ctx=None
  if first:ctx='confirm'
  elif start and f-self.last_block>=16 and trigger(m)=='defend':
   ctx='defend';self.last_block=f
  elif not self.far and f>=self.ready and not locked and not busy and not self.base.move and f-self.last>6 and g>=158 and trigger(m)=='space':
   ctx='space';self.far=True;self.ready=f+72
  if ctx:
   self.choose(m,f,ctx)
   k=self.execute(m,f)
   if k is not None:return k
  k=self.base.next(m,f,locked=locked,busy=busy)
  self.move=self.base.move
  if k is not None:self.label=self.base.label
  return k
