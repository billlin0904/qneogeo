from shared import *
HITS=ROOT/'hits'
def replay(d):
 t=boot();p=source(d);folder=HITS/str(d);folder.mkdir()
 meta=read(p/'manifest.json');gs=read(p/'results.json')
 assert sha(p/'frames.csv')==read(p/'finish.json')['frames']
 with t.Match(False) as m,(p/'frames.csv').open(encoding='utf8') as f:
  m.side,m.me,m.them=0,0x8100,0x8300
  for _ in range(meta['intro']):m.step(0)
  shots=[];last=None;num=0
  for a in csv.DictReader(f):
   rf=int(a['round_frame']);n=int(a['round'])
   if rf==1:last=None
   if rf and hit(m,last):
    st=dict(src=d,frame=int(a['frame']),n=n,rf=rf,**state(m,'confirm'))
    assert gs[n-1]['who']==st['who']
    m.c.save(snap(st));shots.append(st)
   last=m.sample()[1] if rf else None
   m.step(int(a['p1']))
   if rf:
    assert m.sample()[:7]==tuple(int(a[k]) for k in 'hp opp_hp my_act opp_act gap combo meter'.split())
    num+=1
  save(folder/'cases.json',shots);print('verified',num,'confirm',len(shots),flush=True)
def batch():
 HITS.mkdir()
 assert not set(TEST)&set(DEV)
 for k in ('test02','test02b'):
  for f,h in read(TR/k/'protocol.json')['hashes'].items():
   assert sha(MATRIX if f=='matrix.json' else TEAM/f)==h
 save(ROOT/'preserved.json',frozen())
 save(ROOT/'protocol.json',dict(fit=TRAIN,validation=VALID,level8=TEST,
    split='entire cold start',end='first round result + wait for actual handoff or stage end',team=ORDER,
    compare='fixed complete local test02b openings, exclude incomplete d081, no continues',seed=24561))
 def one(d):
  command(__file__,[d],HITS/f'{d}.log');print(d,flush=True)
 with ThreadPoolExecutor(5) as pool:list(pool.map(one,DEV))
if __name__=='__main__':
 if len(sys.argv)==2:replay(int(sys.argv[1]))
 else:batch()
