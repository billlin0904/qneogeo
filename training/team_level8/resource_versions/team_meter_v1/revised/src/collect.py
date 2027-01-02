from sense import *
import csv,time,subprocess as sp
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
ROOT=PRIOR/'samples'
DEV=[1,9,16,25,33,44,52,60,72,83,95,103,115,122,134,144]
def run(delay):
 t=imports()
 src=TR/'test02'/('d%03d'%delay)
 meta,rs=read(src/'manifest.json'),read(src/'results.json')
 assert meta['delay']==delay and delay not in DELAYS
 d=ROOT/str(delay);d.mkdir()
 assert sha(src/'frames.csv')==read(src/'finish.json')['frames']
 count=Counter();data=[];trans=[]
 with t.Match(False) as m,(src/'frames.csv').open(encoding='utf8') as f:
  m.side,m.me,m.them=0,0x8100,0x8300
  for _ in range(meta['intro']):m.step(0)
  end=None;prevblock=False;cool=0;last=-100
  for a in csv.DictReader(f):
   n,rf,frame=int(a['round']),int(a['round_frame']),int(a['frame'])
   if rf==1:
    cool=0;last=-100;prevblock=False
    if end is not None:
     trans.append([end[0],int(a['who']),end[1],m.sample()[6],rs[n-2]['stage']==rs[n-1]['stage']])
   if rf:
    block=guard(m)
    ctx=trigger(m)
    if ctx and (not block or not prevblock) and rf>=cool and (block or rf-last>6):
     obs=state(m,ctx);k=cell(obs)
     if count[k]<12:
      count[k]+=1
      path=d/(str(frame)+'.state')
      m.c.save(path)
      data.append(dict(src=delay,frame=frame,n=n,rf=rf,**obs))
      cool=rf+38
    prevblock=block
    if int(a['p1'])&771:last=rf
   m.step(int(a['p1']))
   if rf:
    assert m.sample()[:7]==tuple(int(a[k]) for k in 'hp opp_hp my_act opp_act gap combo meter'.split()),(frame,m.sample(),a)
    if frame==rs[n-1]['end']:end=int(a['who']),int(a['meter'])
 save(d/'samples.json',data);save(d/'handoffs.json',trans)
 print(delay,len(data),count,flush=True)
def batch():
 ROOT.mkdir()
 def one(k):
  with (ROOT/(str(k)+'.log')).open('xb') as f:
   rc=sp.run([sys.executable,'-B',__file__,str(k)],stdout=f,stderr=sp.STDOUT,creationflags=sp.CREATE_NO_WINDOW).returncode
   print(k,rc,flush=True)
 with ThreadPoolExecutor(5) as p:list(p.map(one,DEV))
if __name__=='__main__':
 if len(sys.argv)==2:run(int(sys.argv[1]))
 else:batch()
