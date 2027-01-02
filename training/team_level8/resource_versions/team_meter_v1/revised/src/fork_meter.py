"""Local response games only. All five replies share exactly the same saved state."""
from probe import *
from collections import defaultdict
import random
FOLDER=OUT/'forks'
WORKERS=7
H=168
def plan():
 rng=random.Random(82461);out=[]
 for split,ds,limit in [('fit',DEV[:12],28),('check',DEV[12:],9)]:
  by=defaultdict(list)
  for d in ds:
   for a in read(ROOT/str(d)/'samples.json'):by[cell(a)].append(a)
  for key,pool in sorted(by.items()):
   rng.shuffle(pool)
   out.extend(dict(split=split,key=key,**a) for a in pool[:limit])
 rng.shuffle(out)
 return out
def simulate(m,st,name,col):
 from branch_game import counter
 from lab import flip
 load(m,st)
 # This flag is only set in forked lab instances. No such write in a match.
 if col!='native':m.r[m.them+0x171]=1
 opt=ResourceMove(m,st,name)
 peak=0;spent=0;prev=st['s'];cast=[];maxed=0
 for t in range(H):
  k=opt.next(m) if opt else None
  if k is None:
   opt=None
   h,q,x,y,g,c,s,z,flag=m.sample()
   # Identical short follow-up, incl. attacking after power-up.
   pad=96 if t<23 or t%54>37 else (128 if g>47 else (34 if t%9<3 else 96))
   k=pad if m.face() else flip(pad)
  other=counter(t,col) if col!='native' else 0
  m.step(k,flip(other) if m.face() else other)
  h,q,x,y,g,c,s,z,flag=m.sample()
  peak=max(peak,c);maxed=max(maxed,int(x==77))
  if s<prev:cast.append([t,x,c]);spent+=prev-s
  prev=s
  if min(h,q)<=0 or m.r[0xa83b]==m.r[0xa83a]==0:break
 taken=st['hp']-h;dmg=st['oh']-q;w=st['who']
 # HP-equivalents; marginal value of carried stocks if KO is imminent.
 death=1-h/104
 diff=stock_after(w,s)-st['carry']
 own=s-st['s']+(min(128,m.r[m.me+0xe9])-min(128,st['gauge']))/128
 end=20*((q==0)-(h==0))
 credit=(1-death)*own*1.8+death*diff*3
 if maxed and h>0 and q>0:credit+=min(h,q,24)/12
 net=dmg-taken+end+credit
 return [round(net,5),dmg,taken,spent,peak,cast,t+1]
def work(j):
 t=imports()
 with t.Match(False) as m,(FOLDER/f'{j}.jsonl').open('x',encoding='utf8') as f:
  m.side,m.me,m.them=0,0x8100,0x8300;m.step(0)
  for st in read(FOLDER/'plan.json')[j::WORKERS]:
   trials={name:[simulate(m,st,name,col) for col in (*COLS,'native')] for name in actions(st)}
   print(json.dumps(dict(st=st,trials=trials)),file=f,flush=True)
def batch():
 FOLDER.mkdir();pool=plan();save(FOLDER/'plan.json',pool)
 print(len(pool),sum(5*len(actions(a)) for a in pool),flush=True)
 def one(j):
  with (FOLDER/f'{j}.log').open('xb') as f:
   sp.run([sys.executable,'-B',__file__,str(j)],stdout=f,stderr=sp.STDOUT,check=True,creationflags=sp.CREATE_NO_WINDOW)
 with ThreadPoolExecutor(WORKERS) as p:list(p.map(one,range(WORKERS)))
 print('complete',flush=True)
def dataset():
 rows=[json.loads(r) for i in range(WORKERS) for r in (FOLDER/f'{i}.jsonl').read_bytes().splitlines()]
 assert len(rows)==len(read(FOLDER/'plan.json'))
 return rows
if __name__=='__main__':
 if len(sys.argv)>1:work(int(sys.argv[1]))
 else:batch()
