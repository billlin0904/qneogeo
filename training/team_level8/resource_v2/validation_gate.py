from long_games import *
OUT=ROOT/'incumbent'
def fit_gate():
 controls={(z['st']['src'],z['st']['frame']):z for f in OUT.glob('*/rows.jsonl') for z in map(json.loads,f.read_bytes().splitlines())}
 pred={(a['src'],a['frame']):a for w in ORDER for a in read(ROOT/f'ppo{w}.json')['validation']}
 assert len(pred)==len(controls)==51
 bykey=defaultdict(list)
 for r in rows():
  s=r['st']
  if s['split']!='check':continue
  idx=s['src'],s['frame']
  comp=controls[idx];a=comp['baseline']
  assert comp['st']==s and s['src'] in VALID and a['sha']==r['arms'][0]['sha']
  assert sha(Path(a['pad']))==a['pad_sha']
  obs=pred[idx]
  assert abs(obs['policy']-sum(z['reward']*p for p,z in zip(obs['prob'],r['arms'])))<1.e-6
  bykey[s['key'].rsplit('/',1)[0]].append(dict(src=idx[0],f=idx[1],policy=obs['policy'],native=utility(a)))
 gate={}
 for k,data in sorted(bykey.items()):
  delta=np.mean([a['policy']-a['native'] for a in data])
  gate[k]=dict(delta=float(delta),enabled=bool(delta>1.e-8),n=len(data),pairs=data)
  print(k,len(data),round(delta,5),gate[k]['enabled'])
 assert len(gate)==9
 save(OUT/'gate.json',gate)

def adapter():
 from manager_v2 import Manager
 class Guarded(Manager):
  def __init__(self,source,log):
   super().__init__(source,log)
   self.gates=read(OUT/'gate.json')
  def choose(self,m,f,ctx):
   w=m.r[m.me+112];gate=self.gates[f'{w}/{ctx}']
   if gate['enabled']:return super().choose(m,f,ctx)
   self.note(f,'defer',ctx=ctx,who=w,stock=m.sample()[6])
   assert self.option is None
 return Guarded
if __name__=='__main__':fit_gate()
