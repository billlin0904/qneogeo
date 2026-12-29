"""State-machine regression tests. No game, model weights or replay needed."""
import sys
from pathlib import Path
import unittest

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'chizuru'),str(HERE.parent/'chizuru/v03')]
from after_guard import (AfterGuard, GUARD_IMPACT, GUARD_STUN, IORI, DAIMON,
                         CHIZURU, mask, window, response, KYO, RALF, CHRIS, YASHIRO, ANDY,
                         LEONA, ROBERT, CHIN)


class FakeMatch:
    me,them=0x8100,0x8300
    def __init__(self,who):
        self.r=bytearray(65536)
        self.r[self.me+112]=who
        self.r[self.me+0x138]=self.r[self.them+0x138]=103
        self.r[self.them+114]=140
        self.r[self.me+114]=36
        self.r[self.me+0xe2]=32
        self.r[self.me+0x125]=8
        self.dist=36
        self.count=0
        self.right=True

    def routine(self,code,b=None):
        b=b or self.me
        self.r[b:b+2]=(code>>16).to_bytes(2,'little')
        self.r[b+2:b+4]=(code&65535).to_bytes(2,'little')

    def gap(self):return self.dist
    def face(self):return self.right
    def sample(self):return (104,104,0,0,self.dist,self.count)

    def release(self):
        self.routine(GUARD_STUN)
        self.r[self.me+0x125]=255
        self.r[self.me+0xd2]=4

    def hit(self):
        self.routine(0)
        self.r[self.me+114]=98
        self.r[self.them+114]=250
        self.r[self.them+0xe2]=96
        self.r[self.them+0x138]-=8
        self.count=1
        self.r[self.them+0x1b1]=1


class GuardTest(unittest.TestCase):
    def test_daimon_extension_does_not_chase_active_string(self):
        for foe,d in ((CHIN,110),(ANDY,121)):
            self.assertEqual(response(DAIMON,foe,103,99,d,0,1,4)[0],'C')
        for foe,d in ((LEONA,71),(LEONA,110),(CHIN,71),(ANDY,131)):
            self.assertIsNone(response(DAIMON,foe,103,99,d,0,1,4)[0])
        self.assertEqual(response(DAIMON,ROBERT,129,129,114,0,0,4)[0],'C')
        self.assertIsNone(response(DAIMON,ROBERT,129,129,143,0,1,4)[0])

    def test_daimon_far_c_is_phase_specific(self):
        for foe,origin,act,gap in [(KYO,116,156,131),(RALF,138,140,89)]:
            self.assertEqual(response(DAIMON,foe,origin,act,gap,0,1,4),('C',0))
            for other,args in [(ANDY,(gap,0,1,4)), (foe,(145,0,1,4)),
                               (foe,(gap,64,1,4)),(foe,(gap,0,4,4))]:
                self.assertIsNone(response(DAIMON,other,origin,act,*args)[0])

    def test_iori_defends_continuation_then_punishes(self):
        for foe,origin,mid,last,new_origin in [
                (CHRIS,147,149,151,147),(YASHIRO,147,148,150,150),(ANDY,151,151,153,151)]:
            self.assertEqual(response(IORI,foe,origin,mid,36,0,0,4)[0],'low')
            self.assertEqual(response(IORI,foe,new_origin,last,36,0,0,4)[0],'C')

    def test_iori_emergency_cancel_needs_confirmed_guard_and_stock(self):
        for right,stock,gauge,hit,foe,expected in [
            (True,1,6,32,CHRIS,mask('6AB')), (False,1,6,32,CHRIS,mask('4AB')),
            (True,0,6,32,CHRIS,None), (True,1,12,32,CHRIS,None),
            (True,1,6,96,CHRIS,None), (True,1,6,32,ANDY,None)]:
            m=FakeMatch(IORI)
            m.right=right
            m.routine(GUARD_IMPACT[0])
            m.r[m.me+0x146]=gauge
            m.r[m.me+0x1e2]=stock
            m.r[m.me+0xe2]=hit
            m.r[m.them+112]=foe
            m.r[m.them+114]=147
            a=AfterGuard(IORI)
            self.assertEqual(a.next(m,2),expected)
            self.assertEqual(a.next(m,3),expected)
            self.assertIsNone(a.next(m,4))

    def begin(self,who=IORI,contact=GUARD_IMPACT[0]):
        m=FakeMatch(who)
        a=AfterGuard(who)
        m.routine(contact)
        self.assertIsNone(a.next(m,2))
        m.r[m.me+0x125]=0
        self.assertIsNone(a.next(m,11))
        m.release()
        self.assertEqual(a.next(m,25),mask('C'))
        self.assertEqual(len(a.events),1)
        return m,a

    def test_both_contact_types_all_fighters(self):
        for who in (IORI,DAIMON,CHIZURU):
            for contact in GUARD_IMPACT:
                self.begin(who,contact)
    def test_passive_guard_does_not_start(self):
        m=FakeMatch(IORI)
        m.release()
        self.assertIsNone(AfterGuard(IORI).next(m,12))
    def test_no_early_mash(self):
        m=FakeMatch(IORI)
        a=AfterGuard(IORI)
        m.routine(GUARD_IMPACT[1])
        self.assertIsNone(a.next(m,2))
        m.release()
        m.r[m.me+0xd2]=5
        self.assertIsNone(a.next(m,21))
        m.r[m.me+0xd2]=4
        m.r[m.them+0x125]=1
        self.assertIsNone(a.next(m,22))
        m.r[m.them+0x125]=0
        self.assertEqual(a.next(m,23),mask('C'))
    def test_range_cancel_and_height(self):
        for who in (IORI,DAIMON,CHIZURU):
            for args in ((140,140,111,0,0,4),(99,140,33,0,0,4),
                         (140,140,40,100,0,4),(140,140,35,0,6,4)):
                self.assertIsNone(window(who,*args))
    def test_guarded_release(self):
        m,a=self.begin()
        m.routine(GUARD_IMPACT[0],m.them)
        m.r[m.them+0x125]=6
        m.r[m.them+0xe2]=32
        self.assertIsNone(a.next(m,29))
        self.assertEqual(a.outcome['reason'],'guarded')
    def test_new_contact_aborts(self):
        m,a=self.begin()
        m.routine(GUARD_IMPACT[1])
        m.r[m.me+0x125]=8
        self.assertIsNone(a.next(m,28))
        self.assertEqual(a.outcome['reason'],'new_block')
        self.assertEqual(a.block['block'],27)
    def test_daimon_handoff(self):
        m,a=self.begin(DAIMON)
        m.hit()
        self.assertIsNone(a.next(m,33))
        self.assertEqual(a.outcome['reason'],'daimon_handoff')
    def test_iori_confirm_both_directions(self):
        for right in (True,False):
            m,a=self.begin()
            m.right=right
            m.hit()
            self.assertEqual(a.next(m,33),0)
            self.assertEqual(a.next(m,36),mask('6A' if right else '4A'))
            self.assertIsNone(a.next(m,57))
            self.assertEqual(a.outcome['reason'],'unconfirmed')
    def test_no_followup_at_distance_or_in_air(self):
        for gap,air in ((58,0),(37,1)):
            m,a=self.begin()
            m.hit()
            m.dist=gap
            m.r[m.them+0x1d7]=air
            self.assertIsNone(a.next(m,33))
            self.assertIsNone(a.active)
    def test_ko_drops_override(self):
        m,a=self.begin()
        m.r[m.them+0x138]=255
        self.assertIsNone(a.next(m,33))
        self.assertEqual(a.outcome['reason'],'terminal')


if __name__=='__main__':unittest.main()
