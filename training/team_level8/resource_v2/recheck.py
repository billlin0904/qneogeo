"""Independent verification from physical inputs; no intervention after clone load."""
from shared import *
from probe_v2 import load
from engine import terminal
import struct
DEST=ROOT/'recheck'
def verify(t,m,st,a):
 load(m,st)
 assert hashlib.sha256(bytes(m.r)).hexdigest()==a['sha']
 pad=ROOT/'branches'/a['pad'];raw=pad.read_bytes()
 assert len(raw)==2*a['frames']
 w=st['who'];opening=None;prev=st['oh'];c0=0;starter=-99;spent=[];base=st['s']
 for i,(k,) in enumerate(struct.iter_unpack('<H',raw),1):
  m.step(k)
  h,q,x,y,g,c,s,z,flag=m.sample()
  if q<prev and x in STARTERS[w] and c==1:starter=i
  if not opening and i-52<=starter<i and starter>=1 and q and q<prev and c>=2 and c>c0 and x in {27:{88,179},2:{209},15:{88,212}}[w]:
   opening=dict(frame=i,stock=s,act=x)
  if s<base:spent.append([i,x,base-s])
  prev=q;c0=c;base=s
  if not min(h,q) or m.r[0xa83a]==m.r[0xa83b]==0:break
 assert (i,h,q,s,spent)==(a['frames'],a['h'],a['q'],a['stock'],a['spent']),a['pad']
 assert all(a[k]==v for k,v in terminal(m,t,st).items())
 return dict(pad=a['pad'],hash=sha(pad),opening=opening)
def lane(k):
 t=boot();jobs=read(ROOT/'schedule.json')
 with t.Match(False) as m:
  m.side,m.me,m.them=0,0x8100,0x8300;m.step(0)
  for j in (['6','4','7','0','2'] if k==0 else ['5','8','3','1']):
   dest=DEST/(j+'.jsonl');p=ROOT/'branches'/j/'rows.jsonl'
   with dest.open('x',encoding='utf8') as log,p.open(encoding='utf8') as f:
    for st in jobs[j]:
     for _ in range(1000):
      line=f.readline()
      if line:break
      time.sleep(1)
     r=json.loads(line);assert r['st']==st
     for a in r['arms']:print(json.dumps(verify(t,m,st,a)),file=log,flush=True)
if __name__=='__main__':
 if len(sys.argv)>1:lane(int(sys.argv[1]))
 else:
  DEST.mkdir()
  with ThreadPoolExecutor(2) as pool:list(pool.map(lambda i:command(__file__,[i],DEST/f'lane{i}.log'),range(2)))
