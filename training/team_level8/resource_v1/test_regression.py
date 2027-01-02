"""Audit corrected inputs and training isolation without starting a match."""
import unittest
from verify_input import check_ab,check_max
from base import *
from run_fc import seal
from fork_meter import dataset,DEV
from collections import Counter

class Regression(unittest.TestCase):
 def test_direction(self):
  self.assertEqual(len(check_ab()),6)
 def test_max(self):
  observations=check_max()
  self.assertEqual(sum(v[4] for v in observations),7)
  for *_,on,timer,success in observations:
   self.assertEqual(on+success,1)
   self.assertEqual(on,int(timer>0))
 def test_replications(self):
  first={(z['st']['src'],z['st']['frame']):z for z in dataset()}
  second=[json.loads(s) for f in (OUT/'revised/forks').glob('*.jsonl') for s in f.read_bytes().splitlines()]
  self.assertEqual(len(first)-len(second),2)
  modified=unchanged=0
  for row in second:
   st=row['st']
   other=first.pop((st['src'],st['frame']))
   self.assertEqual(other['st']['split'],st['split'])
   self.assertNotIn(st['src'],DELAYS)
   for name,arms in row['trials'].items():
    if name=='ab':
     modified+=len(arms)
    else:
     self.assertEqual(arms,other['trials'][name]);unchanged+=len(arms)
  self.assertEqual((modified,unchanged),(995,7130))
  self.assertTrue(all(z['st']['ctx']=='space' for z in first.values()))
 def test_frozen(self):
  self.assertEqual(seal(),read(OUT/'locked.json'))
  self.assertEqual(inventory(),read(OUT/'frozen.json'))
  for f,v in read(OUT/'revised/locked.json').items():
   self.assertEqual(sha(Path(f)),v)
if __name__=='__main__':unittest.main()
