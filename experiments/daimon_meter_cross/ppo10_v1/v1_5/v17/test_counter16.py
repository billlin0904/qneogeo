import unittest
from tactical16 import *
from types import SimpleNamespace as NS
class Check(unittest.TestCase):
    def test_tables(self):
        data=tables()
        self.assertEqual(len(data['wake']),51)
        total=0;changed=0
        for key,rec in data['contexts'].items():
            ctx=key[:-1];stock=int(key[-1]);moves=rec['actions']
            if not stock:self.assertTrue(METER.isdisjoint(moves))
            for form,z in rec['forms'].items():
                b=Band(z)
                self.assertAlmostEqual(min(b.n@b.m),z['value'],places=6)
                for lab in [None,0,0,0,1]:
                    b.see(lab)
                    m,bb,b0,loss,pi=choose_band(b,ctx,stock,moves,.5)
                    changed+=int(max(abs(pi-b.pi))>1e-6)
                    total+=1
                    self.assertLessEqual(loss,.040001)
                self.assertEqual(b.total,4)
                self.assertGreater(b.q[0],b.q[1])
        self.assertGreater(changed,0)
        print('tested',total,changed)
    def test_inputs(self):
        for m in ACT:
            self.assertEqual(inputs(m,-1),[orient(x,-1) for x in inputs(m,1)])
        self.assertEqual(waiting('gap','5C'),24)
    def test_visible(self):
        self.assertEqual(classify('air',123,6,0),'D')
        self.assertEqual(classify('wall',23,7,0),'crouch')
        self.assertEqual(classify('wall',36,7,0),'low')
        self.assertEqual(classify('wave',154,0,27),'heavy')
        self.assertEqual(classify('near',260,7,11),'censored')
if __name__=='__main__':unittest.main()

