from shared import *
from probe_v2 import load
import struct
def audit():
 t=boot();out=[]
 with t.Match(False) as m:
  m.side,m.me,m.them=0,0x8100,0x8300;m.step(0)
  for f in sorted((ROOT/'branches').glob('*/rows.jsonl')):
   for r in map(json.loads,f.read_bytes().splitlines()):
    st=r['st']
    for a in r['arms']:
     if a['end']!='handoff' or stock_after(st['who'],a['stock'])==a['next_s']:continue
     load(m,st)
     for k, in struct.iter_unpack('<H',(ROOT/'branches'/a['pad']).read_bytes()):m.step(k)
     events=[];last=None
     for i in range(a['wait']+1):
      if i:m.step(0)
      v=(m.r[m.me+112],m.sample()[6],m.r[m.me+0xe9],max_on(m.r,m.me))
      if v!=last:events.append((i,*v))
      last=v
     assert last[0]==a['next_who'] and last[1]==a['next_s']
     out.append(dict(pad=a['pad'],events=events))
 save(ROOT/'transfer_audit.json',out)
if __name__=='__main__':audit()
