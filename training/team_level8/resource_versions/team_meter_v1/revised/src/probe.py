from collect import *
from meter_moves import *
def load(m,a):
 m.c.load(ROOT/str(a['src'])/(str(a['frame'])+'.state'))
 assert all(a[k]==v for k,v in state(m,a['ctx']).items())
def smoke():
 t=imports()
 data=[x for d in DEV[:12] for x in read(ROOT/str(d)/'samples.json')]
 with t.Match(False) as m:
  m.side,m.me,m.them=0,0x8100,0x8300
  m.step(0)
  for w in ORDER:
   for ctx in ('space','defend','close'):
    states=sorted([a for a in data if a['who']==w and a['ctx']==ctx],key=lambda a:(a['y'] not in READY,abs(a['g']-30)))
    for name in actions(states[0])[1:]:
     for a in states[:12]:
      load(m,a)
      m.r[m.them+0x171]=1;op=ResourceMove(m,a,name)
      seen=[];peak=0;spent=None;mx=set()
      for i in range(115):
       k=op.next(m) if op else None
       if k is None:op=None
       m.step(k or 0);h,q,x,y,g,c,s,z,flag=m.sample()
       mx.add(m.r[m.me+0x1bb])
       if not seen or seen[-1]!=x:seen.append(x)
       peak=max(peak,c)
       if s<a['s'] and spent is None:spent=i,x,c
       if not min(h,q):break
      if spent or name=='basic' and peak>=3:break
     print(w,name,a['g'],spent,peak,a['oh']-q,seen,sorted(mx)[:3],flush=True)
if __name__=='__main__':smoke()
