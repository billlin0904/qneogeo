"""Check the same pre-input state and two sides, independent of the GUI."""
from probe import OUT,V3,BASE,ref,fb,life,lab,READY
import unittest
from types import SimpleNamespace as Obj
from unittest.mock import patch
from exit_guard import ExitGuard,Exit
from corner_ab import CornerAB
from escapes import defense

class TestExit(unittest.TestCase):
    def test_same_seed(self):
        old=ref.rows(V3/'adaptive2/r04/frames.csv')
        new=ref.rows(OUT/'confirm04/r04/frames.csv')
        self.assertEqual(old[:1278],new[:1278])
        self.assertEqual(new[1278]['rule'],'ab_step')
        self.assertEqual(new[1287]['rule'],'ab_punish')
        self.assertEqual([int(z['iori_act']) for z in new[1278:1390] if int(z['dealt'])],[98,179,142,146,150])
        self.assertEqual(sum(int(z['dealt']) for z in new[1278:1390]),30)
        self.assertEqual(sum(int(z['taken']) for z in new[1278:1390]),0)
        with lab() as c:
            c.load(BASE/'show10/183.state')
            b=ExitGuard(29164)
            for z in new:
                r=c.ram()
                d,i=fb.fighters(r)
                k=b.process(d,i,int(z['original_pad']),r[0x84e2],r[0x82b1])
                self.assertEqual((k,b.note),(int(z['iori_pad']),z['rule']),z['frame'])
                c.step(int(z['daimon_pad']),k)
                d,i=fb.fighters(c.ram())
                self.assertEqual((life(d),life(i),d.x,i.x,d.animation,i.animation),
                    tuple(int(z[key]) for key in 'daimon_hp iori_hp daimon_x iori_x daimon_act iori_act'.split()))
    def sample(self,side=1):
        def actor(code,x,act):
            return Obj(character=code,x=x,y=0,animation=act,hp=80,hitstop=0,routine=next(iter(READY)),contact_flags=0)
        return actor(2,360+side*58,129),actor(27,360,59)
    def test_both_sides(self):
        for side in (1,-1):
            d,i=self.sample(side)
            op=Exit('jd_far_1','gc10',d,i)
            op.fwd=64 if side==1 else 128
            op.roll=10
            op.t=40
            self.assertEqual(op.tick(d,i,0,0),op.fwd^192)
            d.animation=209
            self.assertIsNone(op.tick(d,i,0,0))
            self.assertEqual(op.press,0)
    def test_bounds(self):
        for gap,act,age in [(59,129,0),(58,209,0),(58,129,6),(58,1,0)]:
            d,i=self.sample()
            d.x=i.x+gap
            d.animation=act
            op=Exit('jd_far_1','gc10',d,i)
            op.fwd,op.roll,op.t,op.recovery=64,10,40,age
            self.assertIsNone(op.tick(d,i,0,0))
    def test_protect_only_discretionary_jumps(self):
        with patch.object(CornerAB,'process',return_value=16):
            b=ExitGuard(10)
            d,i=self.sample()
            d.animation=1
            i.animation=31
            b.caution=5
            b.note=''
            self.assertEqual(b.process(d,i,16,0,0),defense(d,i))
            b.note='evade'
            self.assertEqual(b.process(d,i,16,0,0),16)
            b.note=''
            d.animation=155
            self.assertEqual(b.process(d,i,16,0,0),16)
            d.animation=1
            b.caution=1
            self.assertEqual(b.process(d,i,16,0,0),16)
if __name__=='__main__':unittest.main()
