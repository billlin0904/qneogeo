"""Meter decisions lock only until the option resolves or confirmation fails."""
from shared import *
MOVES=['save','abc','ab','cd','cash','formation']
def names(st):
 ctx=st['ctx']
 if ctx=='space':return ['save','abc']
 if ctx=='defend':return ['save','ab','cd']
 assert ctx=='confirm'
 return ['save','cash']+(['formation'] if st['who']==15 and st['x']!=97 else [])
def key(st):
 return f"{st['who']}/{st['ctx']}/"+('last' if st['s']==1 else 'multi')
def sequence(st,name):
 from options import motion
 w,x=st['who'],st['x']
 if w==27:
  first=[96]*10+[33]+[32]*4 if x==97 else [0]*3+[129]+[128]*4+[0]*5
  route='2363214A' if name=='cash' else '214C'
  second=88 if x==97 else 179
 elif w==2:
  first=[0]+[162]
  second=209
  route='6321463214C' if name=='cash' else '6321632146C'
 else:
  first=[0]*2+[129]*6+[0]*7 if x!=97 else [32]*10+[33]*4
  second=212 if x!=97 else 88
  route={'save':'63214D' if x!=97 else '623A','cash':'2141236A','formation':'236236D'}[name]
 min_final={27:25 if x==97 else 23,2:20,15:32 if x!=97 else 26}[w]
 pad=motion(route)
 seq=first+[0]*max(0,min_final-len(first)-len(pad)+6)+pad
 return seq,len(seq)-6,second

class Option:
 def __init__(self,m,st,name):
  assert name in names(st)
  self.name=name;self.st=st;self.tick=0;self.face=m.face()
  self.gate=None;self.confirmed=False;self.ended=False
  if st['ctx']=='confirm':
   self.pad,self.gate,self.second=sequence(st,name)
  else:
   self.pad={'save':([64 if st['x']<33 else 96]*5 if st['ctx']=='defend' else []),'abc':[259]*4,'ab':[257]*4,'cd':[514]*4}[name]
 def next(self,m):
  from lab import flip
  if self.ended:return
  i=self.tick;h,q,x,y,g,c,s,z,flag=m.sample()
  if i>=len(self.pad) or not min(h,q) or h<self.st['hp'] or m.face()!=self.face:
   self.ended=True
   return
  if self.st['ctx']=='defend' and not guard(m):return
  if self.st['ctx']!='defend' and flag:return
  if i==self.gate:
   self.confirmed=c>=2 and q<self.st['oh'] and x==self.second
   if not self.confirmed or self.name!='save' and not s:
    self.ended=True
    return
  self.tick+=1
  return self.pad[i] if self.face else flip(self.pad[i])

