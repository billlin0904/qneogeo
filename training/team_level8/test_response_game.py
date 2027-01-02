import io
import json
from pathlib import Path
import tempfile
import unittest
import team
from controller import read_packet
from response_game import Sensor, Policy, Move, COLS

class Mock:
    me,them=0x8100,0x8300
    def __init__(self,w=27):
        self.r=bytearray(65536)
        self.r[self.me+112]=w
        self.r[self.me+0x138]=self.r[self.them+0x138]=103
        self.x=self.y=1
        self.g=82
        self.h=self.q=104
        self.flag=0
        self.stock=1
        self.right=True
    def sample(self):
        return (self.h,self.q,self.x,self.y,self.g,0,self.stock,255,self.flag)
    def gap(self):return self.g
    def face(self):return self.right

class Decisions(unittest.TestCase):
    def test_fragmented_io(self):
        class Split(io.BytesIO):
            def read(self,n):
                return super().read(min(997,n))
        data=bytes(range(256))*256
        pipe=Split(data+b'!')
        self.assertEqual(read_packet(pipe,65536),data)
        with self.assertRaises(EOFError):read_packet(pipe,3)
        self.assertEqual(read_packet(pipe,10,True),b'')

    def test_only_visible_stock_loss_counts(self):
        m=Mock()
        m.y=135
        m.r[m.them+0x1e2]=2
        sensor=Sensor()
        sensor.read(m)
        self.assertFalse(sensor.spent)
        m.r[m.them+0x1e2]=1
        sensor.read(m)
        self.assertTrue(sensor.spent)
        m.y=0
        sensor.read(m)
        self.assertFalse(sensor.spent)

    def policy(self):
        t=dict(columns=COLS,actions=['check','upper'],M=[[.7,.3,.7,.3],[.3,.7,.3,.7]],
               p=[.5,.5],q=[.25]*4,enabled=True)
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/'test.json'
            src.write_text(json.dumps(dict(tables={'27/meet/0':t})))
            p=Policy(src,io.StringIO())
        p.enter(1)
        return p
    def test_no_enemy_identity_branch(self):
        for foe in (0,10,36):
            m=Mock(15)
            m.x,m.y=35,195
            m.r[m.them+112]=foe
            sensor=Sensor()
            for _ in range(37):self.assertIsNone(sensor.read(m))
            self.assertEqual(sensor.read(m),'15/commit/1')
            m.flag=32
            self.assertIsNone(sensor.read(m))
            m.flag=m.stock=0
            self.assertEqual(sensor.read(m),'15/commit/0')
    def test_no_cut_in_on_lock(self):
        p=self.policy()
        m=Mock()
        p.next(m,1)
        m.g=72
        self.assertIsNone(p.next(m,2,locked=True))
        m.g=65
        self.assertIsNone(p.next(m,3,busy=True))
        self.assertEqual(p.log.getvalue(),'')
    def test_observe_once_and_change_mix(self):
        p=self.policy()
        m=Mock()
        p.next(m,1)
        m.g=72
        self.assertIn(p.next(m,2),(512,34))
        m.y=115
        for f in range(3,39):p.next(m,f)
        m.g,m.y=60,1
        p.next(m,39)
        initial,observed,later=map(json.loads,p.log.getvalue().splitlines())
        self.assertEqual(initial['lam'],0.)
        self.assertEqual(observed['counts'],[0,1,0,0])
        self.assertGreater(later['policy'][1],initial['policy'][1])
        self.assertLessEqual(later['lam']*later['risk'],.040001)
        p.enter(2)
        self.assertFalse(p.counts)
    def test_approach_mirror_stop_and_confirm(self):
        m=Mock(15)
        m.x,m.y,m.right=35,195,False
        move=Move(m,'formation')
        self.assertEqual(move.next(m),64)
        m.g=35
        keys=[move.next(m) for _ in range(12)]
        self.assertIn(512,keys)
        self.assertIsNone(keys[-1])
        self.assertTrue(move.option.cancelled)
        m.g=76
        move=Move(m,'formation')
        m.y=0
        self.assertIsNone(move.next(m))
    def test_outside_option_and_freeze(self):
        p=self.policy()
        m=Mock()
        p.next(m,1)
        m.g=70
        m.r[m.them+0x125]=6
        self.assertIsNone(p.next(m,2))
        p.tables['27/meet/0']['enabled']=False
        m.r[m.them+0x125]=255
        m.g=60
        self.assertIsNone(p.next(m,3))
        self.assertEqual(p.log.getvalue(),'')
    def test_unanswered_attack_decreases_trust(self):
        p=self.policy()
        p.version=2
        p.tables['27/meet/0'].update(lift=4.,discount=0.)
        m=Mock()
        p.next(m,1)
        m.g=70
        self.assertIsNotNone(p.next(m,2))
        m.h-=5
        p.next(m,3)
        m.g=60
        p.next(m,40)
        gates=[z for z in map(json.loads,p.log.getvalue().splitlines()) if z['event']=='gate']
        self.assertEqual(len(gates),2)
        self.assertEqual(gates[0]['prob'],1.)
        self.assertAlmostEqual(gates[1]['prob'],2/3)
