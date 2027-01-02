from base import *
t=imports()
import unittest,tempfile
from play_meter import *
from fork_meter import dataset,DEV
from probe import load

class Tests(unittest.TestCase):
 def test_handoff(self):
  self.assertEqual([stock_after(w,2) for w in ORDER],[2,3,0])
  self.assertEqual(stock_after(2,4),5)
 def test_separation(self):
  rows=dataset()
  self.assertTrue(590<=len(rows)<=598)
  self.assertFalse(any(z['st']['ctx']=='space' and z['st']['activated'] for z in rows))
  self.assertFalse(set(DEV)&set(DELAYS))
  self.assertEqual({z['st']['src'] for z in rows if z['st']['split']=='check'},set(DEV[12:]))
  self.assertEqual(len({(z['st']['src'],z['st']['frame']) for z in rows}),len(rows))
 def test_emulator_spends(self):
  rows=dataset()
  for w in ORDER:
   for name in ['finish','ab','cd','abc']+(['formation'] if w==15 else []):
    casts=[c for z in rows if z['st']['who']==w for b in z['trials'].get(name,[]) for c in b[5]]
    act=dict(abc=77,ab=57,cd=118,formation=187,finish={2:156,27:160,15:176}[w])[name]
    self.assertTrue(any(row[1]==act for row in casts),(w,name,casts[:5]))
 def test_mix(self):
  tables=load_tables();self.assertEqual(len(tables),18)
  models={w:restore(w) for w in ORDER}
  for z in dataset():
   st=z['st'];t=tables[cell(st)]
   p,info=inputs(st,t,np.array([3.,1,0,2]),models[st['who']])
   self.assertAlmostEqual(sum(p),1)
   self.assertGreaterEqual(min(p),0)
   self.assertLessEqual(max((t['p']-p)@t['M']),.04000001)
   self.assertGreater(info['lam'],0)
 def test_manager(self):
  with tempfile.TemporaryDirectory() as d,t.Match(False) as m,(Path(d)/'choices').open('w') as log:
   m.side,m.me,m.them=0,0x8100,0x8300;m.step(0)
   a=Manager(MATRIX,log)
   for n,z in enumerate(dataset()[:36],1):
    st=z['st'];load(m,st);a.enter(n)
    m.r[m.me+0x1e2]=0
    self.assertIsNone(trigger(m))
    load(m,st)
    for f in range(1,55):
     k=a.next(m,f,locked=guard(m))
     self.assertTrue(k is None or 0<=k<1024)
     m.step(k or 0)
     if min(m.sample()[:2])==0:break
   a.log.close()
   events=[json.loads(s) for s in (Path(d)/'meter.jsonl').read_bytes().splitlines()]
   self.assertTrue(any(e['event']=='observe' for e in events))
   self.assertEqual({e['st']['who'] for e in events if e['event']=='choice'},set(ORDER))
if __name__=='__main__':unittest.main()
