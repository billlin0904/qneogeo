import unittest
import numpy as np
from strategy import Book, ROOT, blend, GAMMA
from cover import Cover, contact, zone, ROWS,COLS,threat
from cover_driver import GuardDriver,attach_cover
from test_punish import fixture
from lab import mask
from seal_wake import enable


class AESOpening(unittest.TestCase):
    def test_boss_flag_is_specific_to_stage_8_and_cpu_seat(self):
        from single_live import check_aes_opening
        m=fixture()
        r=m.r
        for k,v in ((0xa7eb,8),(0xa85d,13),(0xa85e,36),(0x8170,15),(0x8370,36),
                    (0x8271,0),(0x8471,129),(0x8238,103),(0x8438,103),(0x84d7,1)):
            r[k]=v
        with self.assertRaises(AssertionError):
            m.check(36)
        before=bytes(r)
        self.assertTrue(check_aes_opening(m,36))
        self.assertEqual(before,bytes(r))
        r[0x8471]=1
        with self.assertRaises(ValueError):
            check_aes_opening(m,36)
        r[0x8471]=129
        r[0xa7eb]=7
        with self.assertRaises(AssertionError):
            check_aes_opening(m,36)
        r[0x84d7]=0
        self.assertFalse(check_aes_opening(m,36))


class AfterBlock(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.book=Book(ROOT/'runs/v03')
        enable(cls.book)
        attach_cover(cls.book)

    def setUp(self):
        self.book.cover_counts.clear()

    def blocked(self):
        m=fixture()
        m.r[m.me+114]=169
        m.r[m.them+114]=30
        m.r[m.me+0x125]=m.r[m.them+0x125]=10
        m.r[m.them+0xe2]=32
        m.step=lambda _:None
        return m

    def test_contact_not_guard_pose_chip_or_hit(self):
        m=self.blocked()
        self.assertTrue(contact(m))
        for addr,value in [(m.them+0xe2,0),(m.me+0x125,255),(m.them+0x125,0),
                           (m.them+0x1b1,1),(m.me+114,212),(m.them+114,263&255)]:
            before=m.r[addr]
            m.r[addr]=value
            self.assertFalse(contact(m))
            m.r[addr]=before

    def test_cover_interrupts_unsafe_followup_once(self):
        m=self.blocked()
        d=GuardDriver(m,self.book)
        d.follow.extend([2,130])
        d.current=object()
        d.tick(0)
        self.assertIsNone(d.current)
        self.assertFalse(d.follow)
        self.assertIsNone(d.poll())
        key,_,rec=d.pick_cover(np.random.default_rng(1))
        self.assertEqual(key,mask('1'))
        self.assertEqual(rec['game']['table'],'recover-close')
        d.tick(key)
        self.assertFalse(d.cover_due)
        self.assertEqual(d.cover_count,0)
        m.r[m.them+114]=135
        for _ in range(8):
            d.tick(d.poll())
        self.assertEqual(d.cover_count,1)
        self.assertEqual(d.counts[COLS.index('special')],1)
        new=GuardDriver(m,self.book)
        self.assertEqual(new.counts.sum(),1.)
        new.arm(zone(88))
        new.trigger={}
        _,_,rec=new.pick_cover(np.random.default_rng(2))
        self.assertGreater(rec['game']['lam'],0)
        m.r[m.them+114]=99
        new.tick(0)
        self.assertAlmostEqual(new.counts.sum(),GAMMA+1)
        m.r[m.them+112]=5
        self.assertEqual(GuardDriver(m,self.book).counts.sum(),0)

    def test_legal_rows_and_nash_budget(self):
        self.assertNotIn('retry_c',ROWS)
        for key in [zone(55),zone(56)]:
            t=self.book.cover_tables[key]
            self.assertLess(max(t['M']@t['q'])-min(t['p']@t['M']),1e-6)
            for counts in np.eye(len(COLS))*12:
                p,mix,info=blend(t,counts,np.ones(len(ROWS),bool))
                self.assertAlmostEqual(sum(mix),1)
                self.assertLessEqual(max((p-mix)@t['M']),.040001)

    def test_dash_check_by_range_only_after_unlock(self):
        m=self.blocked()
        m.r[m.them+114]=45
        opt=Cover('check_rush')
        self.assertEqual(opt.next(m),96)
        m.r[m.me+114]=0
        m.r[m.me+0x125]=255
        m.r[m.them+24]=90
        self.assertEqual(opt.next(m),96)
        m.r[m.them+24]=53
        self.assertEqual(opt.next(m),mask('2A'))
        m.r[m.them+114]=49
        self.assertIsNone(threat(m))

    def test_repeated_guard_release_and_side(self):
        m=self.blocked()
        m.r[m.me+114]=0
        m.r[m.me+0x125]=255
        o=Cover('switch_low')
        self.assertEqual(o.next(m),64)
        m.r[m.me+24]=89
        self.assertEqual(o.next(m),128)
        for _ in range(14):
            o.next(m)
        self.assertEqual(o.next(m),160)
        for _ in range(35):
            o.next(m)
        self.assertIsNone(o.next(m))
