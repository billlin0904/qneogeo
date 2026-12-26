import unittest
from types import SimpleNamespace as NS
from live19 import Cross,Live,available
from cue19 import cue,new_key
from policy19 import decision,load19
from test18 import Check,Tests,TestDefense

class Timing(unittest.TestCase):
    def test_mirror(self):
        for sign in (-1,1):
            a=Cross();l=NS(action='stand_guard',events=[],super_keys=[],reply=NS(active=False))
            observed=[]
            for j,g in enumerate((22,18,14,10,6,2)):
                e=NS(p=NS(animation=123,x=sign*g),d=NS(animation=29,x=0),r=bytearray(65536),
                     hist=[(0,29,123,g,(-85,-84,-83,-80,-76,-71)[j],103,103)])
                observed.append(a.adjust(l,e,64 if sign>0 else 128))
            self.assertEqual(len(l.events),1)
            self.assertEqual(observed[-1],128 if sign>0 else 64)
            self.assertEqual(observed[:5],[64 if sign>0 else 128]*5)
            e.r[0x8425]=9
            self.assertEqual(a.adjust(l,e,96),96)
    def test_reject(self):
        for y,p,d in [(0,123,0),(-20,115,0),(-20,123,85)]:
            self.assertIsNone(cue([(x,y,p,d) for x in (14,10,6,2)]))
        self.assertIsNone(cue([(x,-16,123,0) for x in (1,6,11,16)]))
        for i in (1,2,256,512,257,16,144,None):self.assertFalse(available(NS(),i))
        self.assertFalse(available(NS(action='super'),64))
        self.assertEqual(new_key(1,8,1,1,-10,123,0,64),64)
    def test_wiring(self):
        import bench19
        self.assertIs(bench19.fight.__globals__['Live'],Live)
        self.assertEqual(decision([10,4.,4,80,5,3,4,2.5,1,0,3,1]),3)
        self.assertFalse(load19().training)
if __name__=='__main__':unittest.main(argv=['tests'],verbosity=2)
