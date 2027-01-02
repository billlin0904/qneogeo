from actions_v2 import *
def load(m,st):
 m.c.load(snap(st))
 assert m.r[0x8471]==129
 assert all(v==st[k] for k,v in state(m,st['ctx']).items())
def hits():
 return [s for d in DEV for s in read(ROOT/'hits'/str(d)/'cases.json')]
def probe():
 t=boot();c=Counter();stats=Counter()
 with t.Match(True) as m:
  m.side,m.me,m.them=0,0x8100,0x8300;m.step(0)
  for st in hits():
   if st['src'] not in TRAIN:continue
   for name in names(st):
    load(m,st);opt=Option(m,st,name)
    tag=(st['who'],st['x'],name);seen=set()
    for i in range(69):
     k=opt.next(m)
     m.step(k or 0)
     h,q,x,y,g,cnt,s,z,flag=m.sample()
     if x>=110:seen.add(x)
     if not min(h,q):break
    stats[tag,'all']+=1;stats[tag,'confirm']+=opt.confirmed;stats[tag,'cast']+=int(s<st['s'])
    c[tag,tuple(sorted(seen))]+=1
 for tag in sorted(set(z[0] for z in stats)):
  print(tag,[stats[tag,v] for v in ['all','confirm','cast']],[(z[1],v) for z,v in c.most_common() if z[0]==tag][:2])
if __name__=='__main__':probe()
