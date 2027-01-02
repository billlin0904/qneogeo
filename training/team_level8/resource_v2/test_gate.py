import unittest
from shared import *
t=boot()
from validation_gate import adapter
import test_v2
if __name__=='__main__':
 test_v2.Manager=adapter()
 class GuardedTest(test_v2.Tests):
  def test_heldout_forks(self):
   table=read(ROOT/'incumbent/gate.json')
   self.assertEqual(len(table),9)
   self.assertEqual(sum(z['n'] for z in table.values()),51)
   for z in table.values():
    self.assertTrue(set(a['src'] for a in z['pairs'])<=set(VALID))
    self.assertEqual(z['enabled'],z['delta']>1.e-8)
 unittest.main()

