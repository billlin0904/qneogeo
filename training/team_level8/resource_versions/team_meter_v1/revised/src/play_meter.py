"""Optional manager at the existing team's action boundary. No RAM writes."""
from train_meter import restore,inputs
from meter_math import *
from response_game import Policy,intent

class Manager:
 def __init__(self,source,log):
  self.base=Policy(source,log)
  self.log=Path(log.name).with_name('meter.jsonl').open('x',encoding='utf8',buffering=1)
  self.tables=load_tables()
  self.models={w:restore(w) for w in ORDER}
  self.counts={}
 def enter(self,n):
  self.base.enter(n);self.round=n;self.cool=0;self.last=-100
  self.move=self.pending=None;self.block=False;self.rng=np.random.default_rng(12803+n)
  for p in self.counts.values():p*=.5
 def note(self,f,kind,**z):
  print(json.dumps(dict(n=self.round,f=f,event=kind,**z)),file=self.log)
 def observe(self,m,f):
  if self.pending is None:return
  who,ctx,start,old=self.pending
  r,b=m.r,m.them
  y=m.sample()[3]
  if f-start>24 or y>=250 or r[b+0xe2]&96:
   self.pending=None
   return
  reply=intent(y)
  if reply and (y!=old or f-start>=8) and (reply!='wait' or f-start>=8):
   counts=self.counts[who,ctx]
   counts*=GAMMA;counts[COLS.index(reply)]+=1
   self.note(f,'observe',who=who,ctx=ctx,start=start,reply=reply,counts=counts.tolist())
   self.pending=None
 def next(self,m,f,locked=False,busy=False):
  self.observe(m,f)
  block=guard(m);first=block and not self.block;self.block=block
  if self.move is not None and self.move is not self.base.move:
   if not locked or block and self.move.name in ('ab','cd'):
    k=self.move.next(m)
    if k is not None:
     self.base.next(m,f,locked=True,busy=True)
     return k
   self.move=None
  if first or (not locked and not busy and not self.base.move and f-self.last>6):
   ctx=trigger(m)
   if ctx and ((first and ctx=='defend') or (ctx!='defend' and f>=self.cool)):
    st=state(m,ctx);w=st['who'];key=cell(st);t=self.tables[key]
    counts=self.counts.setdefault((w,ctx),np.zeros(4))
    mix,info=inputs(st,t,counts,self.models[w])
    u=self.rng.random()
    i=min(len(mix)-1,int(np.searchsorted(np.cumsum(mix),u,side='right')))
    name=t['actions'][i]
    self.note(f,'choice',st=st,key=key,name=name,u=u,counts=counts.tolist(),**info)
    self.pending=w,ctx,f,st['y']
    self.cool=f+(72 if ctx=='space' else 32)
    # Bank defers to the unmodified team player including existing hit confirms.
    if name!='bank':
     self.move=ResourceMove(m,st,name)
     k=self.move.next(m)
     if k is not None:
      self.base.next(m,f,locked=True,busy=True)
      self.label='meter/'+name
      return k
     self.move=None
  k=self.base.next(m,f,locked=locked,busy=busy)
  self.move=self.base.move
  if k is not None:self.label=self.base.label
  return k
