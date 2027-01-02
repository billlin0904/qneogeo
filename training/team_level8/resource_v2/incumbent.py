"""Additional paired baseline: same fresh controllers with no resource override."""
from shared import *
import engine
from recheck import verify
OUT=ROOT/'incumbent'
class Native(engine.Forced):
 def enter(self,n):
  super().enter(n)
  self.begun=True
def one(job):
 t=boot();states=read(OUT/'schedule.json')[job];w=states[0]['who']
 path=OUT/job;path.mkdir()
 engine.Forced=Native
 with ExitStack() as stack,(path/'rows.jsonl').open('x',encoding='utf8') as log:
  team=engine.team_for(t,path,stack,w);m=stack.enter_context(t.Match(True))
  m.side,m.me,m.them=0,0x8100,0x8300;m.step(0)
  for i,st in enumerate(states):
   a,pad=engine.simulate(t,m,team,st,'native')
   target=path/f'{i}.u16';target.write_bytes(pad)
   a['pad']=str(target)
   audit=verify(t,m,st,a)
   print(json.dumps(dict(st=st,baseline=dict(**a,opening=audit['opening'],pad_sha=audit['hash']))),file=log,flush=True)
def batch():
 OUT.mkdir();jobs={}
 val=[z for z in read(ROOT/'plan.json') if z['split']=='check']
 for w,n in [(27,4),(2,2),(15,1)]:
  for j in range(n):jobs[str(len(jobs))]=[s for s in val if s['who']==w][j::n]
 save(OUT/'schedule.json',jobs)
 save(OUT/'protocol.json',dict(method='Exploratory adoption, choose resource policy only when paired expected utility at cold posterior exceeds original controller on the 4 validation launches, by role and context. Ties return to original.',fit=TRAIN,tune=VALID,player_hash={p.name:sha(p) for p in [*ROOT.glob('*.pt'),ROOT/'games.json']}))
 with ThreadPoolExecutor(7) as pool:list(pool.map(lambda k:command(__file__,[k],OUT/f'{k}.log'),jobs))
if __name__=='__main__':
 if len(sys.argv)>1:one(sys.argv[1])
 else:batch()
