import unittest
from types import SimpleNamespace

from punish import ConfirmC, PunishDriver, INDEX, AFTER_CHIP
from lab import Match, mask


def fixture():
    m = Match.__new__(Match)
    m.r = bytearray(65536)
    m.me,m.them,m.side = 0x8100,0x8300,0
    m.r[m.them+112] = 15
    m.r[m.them+24] = 39
    m.r[m.me+0x138] = m.r[m.them+0x138] = 90
    m.r[m.me+0x1e2] = 1
    m.r[m.me+114] = 36
    m.r[m.them+114] = 169
    m.r[0xa83b] = 0x55
    return m


class TestC(unittest.TestCase):
    def test_no_second_hit_no_super(self):
        m = fixture()
        opt = ConfirmC(m)
        for _ in range(10):
            opt.next(m)
        m.r[m.them+0x138] -= 9
        m.r[m.me+114], m.r[m.them+114], m.r[m.them+0x1b1] = 98, 50, 1
        opt.next(m)
        self.assertEqual(opt.next(m),mask('6A'))
        m.r[m.me+114] = 212
        for _ in range(12,17):
            self.assertEqual(opt.next(m),mask('6A'))
        for _ in range(17,42):
            self.assertFalse(opt.next(m) & 3)
        self.assertIsNone(opt.next(m))
        self.assertTrue(opt.cancelled)

    def test_chip_guard_constraints(self):
        for foe,chip,freeze,gap,expected in [
                (15,1,10,39,INDEX['poke']), (15,1,10,51,INDEX['mid_clone']),
                (15,0,10,39,None), (15,1,0,39,None), (15,1,10,53,None),
                (0,1,10,39,None)]:
            m = fixture()
            m.r[m.them+24] = gap
            m.r[m.them+112] = foe
            d = PunishDriver(m,SimpleNamespace(v={}))
            def impact(k):
                m.r[m.me+0x138] -= chip
                m.r[m.me+0x125] = m.r[m.them+0x125] = freeze
            m.step = impact
            d.tick(96)
            m.r[m.me+0x125] = m.r[m.them+0x125] = 255
            d.frames = AFTER_CHIP-1
            d.poll()
            self.assertIsNone(d.forced)
            d.frames += 1
            d.poll()
            self.assertEqual(d.forced,expected)

    def test_block_or_far_or_air(self):
        for act,opp,dy in [(98,36,0),(99,52,0),(98,52,31)]:
            m = fixture()
            opt = ConfirmC(m)
            m.r[m.me+114] = act
            m.r[m.them+114] = opp
            m.r[m.me+38] = dy
            m.r[m.them+0x138] -= 1
            m.r[m.them+0x1b1] = 1
            keys = [opt.next(m) for _ in range(17)]
            self.assertEqual(keys,[mask('C')]*6+[0]*10+[None])
