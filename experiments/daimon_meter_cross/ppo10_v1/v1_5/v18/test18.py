import unittest
from types import SimpleNamespace as NS
from engine18 import *
from live18 import Guard
from guard18 import contact
from build18 import samples,aggregate,FORMS
from policy18 import load,posture
from test_jump17 import Check,Tests

class TestDefense(unittest.TestCase):
    def test_bank(self):
        raw=aggregate(samples())
        tab=load()[1]
        self.assertEqual(tab,{k:v for k,v in raw.items() if v['active']})
        for form in FORMS:
            levels={v['level'] for k,v in tab.items() if k[:2]==form}
            self.assertEqual(levels,{'upper','mid','low'})
        for k,v in tab.items():
            self.assertGreaterEqual(v['n'],2)
            self.assertEqual(v[v['level']],v['n'])
            if v['level']!='upper':
                for low in (0,1):
                    self.assertEqual(posture(v,k[-1],0,v['maxGap'],low),int(v['level']=='low'))
    def test_hitstop(self):
        self.assertEqual([contact(a,b) for a,b in ((255,10),(10,9),(0,255),(255,0),(3,6))],[True,False,False,False,True])
    def test_switch(self):
        for sign in (1,-1):
            guard=Guard();ram=bytearray(65536)
            p=NS(animation=159,character=36,x=80*sign);d=NS(animation=23,character=2,x=0)
            ram[0x82d7]=1;ram[0x8425]=255
            e=NS(p=p,d=d,r=ram,hist=[(0,23,159,80,0,90,90)])
            actor=NS(action='boss_low',events=[],bot=NS(pending=[]),super_keys=[],reply=NS(active=False))
            low=orient(96,sign);high=orient(64,sign)
            guard.advance(e);self.assertEqual(guard.adjust(actor,e,low),low)
            d.animation=36;ram[0x8425]=10;ram[0x83e2]=160;guard.advance(e)
            self.assertEqual(guard.stage,2)
            for x in (1,2,256,512,131,514,16):self.assertEqual(guard.adjust(actor,e,x),x)
            self.assertEqual(guard.adjust(actor,e,low),high)
            ram[0x8425]=9;guard.advance(e);self.assertEqual(guard.stage,2)
            self.assertEqual(guard.adjust(actor,e,low),high)
            self.assertEqual(len(actor.events),1)
            p.animation=115;e.hist=[(0,36,115,80,0,90,90)]
            guard.advance(e);self.assertEqual(guard.stage,1)
            self.assertEqual(guard.adjust(actor,e,high),low)
            d.animation=266;self.assertEqual(guard.adjust(actor,e,high),high)
            p.animation=222;d.animation=23;guard.advance(e)
            self.assertEqual(guard.adjust(actor,e,low),low)
    def test_runner(self):
        import bench18
        self.assertIs(bench18.fight.__globals__['Live'],bench18.Live)
        self.assertEqual(bench18.Live.__module__,'live18')
        self.assertEqual(bench18.roster,FORMS)
if __name__=='__main__':unittest.main(argv=['tests'],verbosity=2)
