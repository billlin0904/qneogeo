"""Cold boot AES TEAM PLAY. No snapshot import, manual inputs, or continue."""
from shared import *
from campaign import identity

def one(arm,delay):
 t=boot()
 from broadcast import match
 if arm=='revised':
  from play_meter import Manager
  modeldir=REV
 elif arm=='guarded':
  from validation_gate import adapter
  Manager=adapter()
  modeldir=ROOT
 else:
  assert arm=='long'
  from manager_v2 import Manager
  modeldir=ROOT
 class Player(t.Team):
  def enter(self,m,n):
   super().enter(m,n)
   print(json.dumps(dict(n=n,st=tstate(m))),file=entries)
  def step(self,m):
   k,tag=super().step(m)
   if k&771:self.adapt.last=self.frame
   return k,tag
 def tstate(m):return state(m,'start')
 dest=ROOT/'local'/arm/f'd{delay:03d}';dest.mkdir()
 old=read(source(delay)/'manifest.json')
 meta=dict(mode='AES TEAM PLAY',intro=t.INTRO,level=8,seed=t.SEED,menu=t.KEYS,
           delay=delay,order=list(t.ORDER),hashes=identity(MATRIX),model=t.digest(t.MODEL/'model/chizuru_ppo.pt'))
 assert meta==old,(meta.keys(),old.keys())
 save(dest/'manifest.json',dict(**meta,arm=arm,gate=sha(ROOT/'incumbent/gate.json') if arm=='guarded' else None,policy={k.name:sha(k) for k in [*modeldir.glob('*.pt'),modeldir/'games.json']}))
 before=time.monotonic()
 with ExitStack() as stack:
  a=Player(dest,stack)
  entries=stack.enter_context((dest/'entries.jsonl').open('x',encoding='utf8',buffering=1))
  a.adapt=Manager(MATRIX,stack.enter_context((dest/'choices.jsonl').open('x',encoding='utf8',buffering=1)))
  stack.callback(a.adapt.log.close)
  m=stack.enter_context(t.Match(True));m.side,m.me,m.them=0,0x8100,0x8300
  for _ in range(t.INTRO):m.step(0)
  with (dest/'frames.csv').open('x',newline='',encoding='utf8') as log:
   result=match(dest,m,a,None,log,delay)
 z=result[-1];assert z['points'][1]==3 or (z['boss'] and z['points'][0]==1)
 assert read(source(delay)/'finish.json')['opening']==result[0]['cpu']
 save(dest/'finish.json',dict(delay=delay,clear=bool(z['boss'] and z['hp']>z['enemy_hp']),stages=z['stage'],
      rounds=len(result),wins=sum(g['outcome']=='W' for g in result),opening=result[0]['cpu'],
      seconds=round(time.monotonic()-before,2),frames=sha(dest/'frames.csv')))

def run(arm,workers,delays):
 d=ROOT/'local'/arm;d.mkdir(parents=True,exist_ok=True)
 def play(offset):
  assert offset in TEST
  command(__file__,['one',arm,offset],d/f'd{offset:03d}.log')
  print(arm,offset,read(d/f'd{offset:03d}'/'finish.json'),flush=True)
 with ThreadPoolExecutor(workers) as pool:list(pool.map(play,delays))
if __name__=='__main__':
 if sys.argv[1]=='one':one(sys.argv[2],int(sys.argv[3]))
 else:run(sys.argv[1],int(sys.argv[2]),list(map(int,sys.argv[3:])) or TEST)

