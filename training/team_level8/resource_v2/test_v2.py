import tempfile,unittest
from shared import *
t=boot()
from manager_v2 import *
from probe_v2 import load
class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.data=rows();cls.T=tables();cls.nets={w:restore(w) for w in ORDER}
 def test_training_isolation(self):
  self.assertFalse(set(DEV)&set(TEST));self.assertFalse(set(TRAIN)&set(VALID))
  self.assertEqual(len(self.data),246)
  self.assertEqual(len({(r['st']['src'],r['st']['frame']) for r in self.data}),246)
  self.assertEqual(sum(len(r['arms']) for r in self.data),595)
  self.assertEqual({r['st']['src'] for r in self.data if r['st']['split']=='check'},set(VALID))
  self.assertEqual(read(ROOT/'preserved.json'),frozen())
 def test_actual_handoffs(self):
  hand=set();settled={a['pad']:a['events'] for a in read(ROOT/'transfer_audit.json')}
  for row in self.data:
   s=row['st']
   for a in row['arms']:
    u=a['reward']
    self.assertTrue(0<=u<=1)
    self.assertIn(a['end'],['handoff','next_cpu','out','clear'])
    if a['end']=='handoff':
     at_ko=a['stock']
     if a['pad'] in settled:
      trace=settled[a['pad']]
      self.assertEqual((trace[0][2],trace[-1][2]),(at_ko,a['next_s']))
      at_ko=[v[2] for v in trace if v[1]==s['who']][-1]
     self.assertEqual(a['next_s'],stock_after(s['who'],at_ko))
     self.assertEqual(a['next_who'],ORDER[ORDER.index(s['who'])+1]);hand.add(s['who'])
    if a['end']=='next_cpu':self.assertEqual(a['next_who'],s['who'])
    if a['end']=='out':self.assertEqual(u,0)
    if a['end']=='clear':self.assertEqual(u,1)
  self.assertEqual(hand,{27,2})
 def test_matrix_and_safety(self):
  for w in ORDER:
   for k,t in self.T.items():
    self.assertEqual(t['M'].shape,(len(t['actions']),4))
    self.assertLess(max(t['M']@t['q'])-min(t['p']@t['M']),1.e-6)
  for r in self.data:
   s=r['st'];tab=self.T[table_id(s)]
   for counts in (np.zeros(4),np.array([0.,8.,1.,0.])):
    p,info=decide(s,tab,counts,self.nets[s['who']])
    self.assertEqual(len(p),len(names(s)));self.assertGreaterEqual(min(p),0)
    self.assertAlmostEqual(sum(p),1)
    self.assertAlmostEqual(info['lam'],.45*sum(counts)/(4+sum(counts)))
    self.assertLessEqual(max((tab['p']-p)@tab['M']),.0400001)
    self.assertEqual(info['q'][1]>.25,bool(sum(counts)))
 def test_second_confirm(self):
  class Fake:
   def face(self):return True
   def sample(self):return 60,55,self.x,12,30,self.combo,self.s,0,0
  f=Fake()
  for w in ORDER:
   for x in STARTERS[w]:
    s=dict(who=w,x=x,ctx='confirm',hp=60,oh=61)
    for name in names(s):
     for combo,stock in [(1,1),(2,1),(2,0)]:
      opt=Option(f,s,name);f.combo=combo;f.s=stock;f.x=opt.second
      opt.tick=opt.gate
      self.assertEqual(opt.next(f) is not None,combo>=2 and (stock>0 or name=='save'))
 def test_manager(self):
  with tempfile.TemporaryDirectory() as d,t.Match(False) as m,(Path(d)/'choices').open('x') as log:
   m.side,m.me,m.them=0,0x8100,0x8300;m.step(0)
   a=Manager(MATRIX,log)
   try:
    for n,r in enumerate([r for r in self.data if r['st']['split']=='check'],1):
     s=r['st'];load(m,s);a.enter(n)
     if s['ctx']=='confirm':a.prev=s['oh']+1
     for f in range(1,48):
      pad=a.next(m,f,locked=guard(m))
      self.assertTrue(pad is None or 0<=pad<1024)
      m.step(pad or 0)
      if not min(m.sample()[:2]):break
   finally:a.log.close()
   events=[json.loads(s) for s in (Path(d)/'meter.jsonl').read_bytes().splitlines()]
   self.assertTrue(any(e['event']=='observe' for e in events))
   self.assertEqual({e['st']['who'] for e in events if e['event']=='choice'},set(ORDER))
   self.assertEqual({e['st']['ctx'] for e in events if e['event']=='choice'},{'space','defend','confirm'})
   self.assertTrue(all(e['st']['s']>0 for e in events if e['event']=='choice'))
if __name__=='__main__':unittest.main()

