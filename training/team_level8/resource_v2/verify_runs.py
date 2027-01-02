"""Reproduce a cold start from physical P1 inputs alone. Check seven live RAM columns."""
from shared import *
ARM=os.getenv('REPLICATE_ARM','long')
D=ROOT/('replication' if ARM=='long' else 'replicate_'+ARM)
def verify(delay):
 t=boot()
 p=ROOT/'local'/ARM/f'd{delay:03d}'
 count=frames=0
 with t.Match(False) as m,(p/'frames.csv').open(encoding='utf8') as f:
  m.side,m.me,m.them=0,0x8100,0x8300
  for _ in range(t.INTRO):m.step(0)
  header=f.readline().strip().split(',')
  assert 'p1' in header
  keys=bytearray()
  for _ in range(1000000):
   pos=f.tell()
   line=f.readline()
   if not line or not line.endswith('\n'):
    if (p/'finish.json').exists() and pos==f.tell():break
    f.seek(pos);time.sleep(.25);continue
   a=dict(zip(header,next(csv.reader([line]))))
   frames+=1
   assert int(a['frame'])==frames and int(a['p2'])==0
   k=int(a['p1']);keys.extend(k.to_bytes(2,'little'))
   m.step(k)
   if int(a['round_frame']):
    assert m.sample()[:7]==tuple(int(a[col]) for col in 'hp opp_hp my_act opp_act gap combo meter'.split()),frames
    assert m.r[0x8170]==int(a['who']) and m.r[0x8370]==int(a['cpu']) and m.r[0xa83b]==int(a['clock_bcd'])
    count+=1
  assert sha(p/'frames.csv')==read(p/'finish.json')['frames']
  assert count==sum(a['frames'] for a in read(p/'results.json'))
  with (p/'p1.u16').open('xb') as dest:dest.write(keys)
  save(p/'replicated.json',dict(live=count,frames=frames,pad=sha(p/'p1.u16')))
def batch():
 D.mkdir()
 todo=set(TEST);pool=ThreadPoolExecutor(4);futures=[]
 while todo:
  for d in TEST:
   p=ROOT/'local'/ARM/f'd{d:03d}'/'frames.csv'
   if d in todo and p.exists() and p.stat().st_size>8192:
    futures.append(pool.submit(command,__file__,[d],D/f'{d}.log'));todo.remove(d)
  time.sleep(1)
 for job in futures:job.result()
 pool.shutdown()
if __name__=='__main__':
 if len(sys.argv)>1:verify(int(sys.argv[1]))
 else:batch()

