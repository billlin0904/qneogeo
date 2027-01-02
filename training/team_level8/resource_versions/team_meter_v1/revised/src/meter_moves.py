"""Physical input options shared by clones and the live player."""
from sense import *
COLS=('rush','strike','air','wait')
OPTIONS=('bank','basic','finish','abc','ab','cd','formation')
def actions(st):
 if st['ctx']=='defend':return ['bank','ab','cd']
 if st['ctx']=='space':return ['bank','abc']
 return ['bank','basic','finish']+(['formation'] if st['who']==15 else [])

def route(w,super_move):
 from options import motion
 if w==27:
  # 2B 2A, buffer directions during hitstop, require hit #2 before A.
  pad=[288]+[96]*20+[33]+[32]*4
  return (pad+motion('2363214A'),{21:1,38:2}) if super_move else (pad+[32]*5+motion('214A'),{21:1,35:2})
 if w==2:
  pad=[33]*4+[0]*7+[162]
  return (pad+motion('6321463214C'),{11:1,30:2}) if super_move else (pad+[0]*7+motion('632146C'),{11:1,29:2})
 raise ValueError(w)

class ResourceMove:
 def __init__(self,m,st,name):
  from options import Option
  self.tick=0;self.st=st;self.name=name;self.face=m.face();self.gates={}
  self.opt=None
  assert name in actions(st)
  if name in ('ab','cd','abc'):
   self.pad=[dict(ab=257,cd=514,abc=259)[name]]*4
  elif name=='bank':
   self.pad=[96]*8
  elif st['who']==15:
   self.opt=Option(m,dict(finish='seal',formation='formation',basic='low_dp')[name])
  else:
   self.pad,self.gates=route(st['who'],name=='finish')
 def next(self,m):
  from lab import flip
  h,q,x,y,g,c,s,z,flag=m.sample()
  i=self.tick
  if not min(h,q) or h<self.st['hp'] or m.face()!=self.face:return
  if self.name in ('ab','cd') and not guard(m):return
  if self.name not in ('ab','cd','bank') and flag:return
  self.tick+=1
  if self.opt:return self.opt.next(m)
  if i>=len(self.pad):return
  if i in self.gates and (q>=self.st['oh'] or c<self.gates[i]):return
  return self.pad[i] if self.face else flip(self.pad[i])
