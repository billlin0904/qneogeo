import unittest

from seal_wake import SealDriver, enable, PREFIX
from strategy import Book, INDEX, ROOT
from test_punish import fixture


class SealChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.book = Book(ROOT/'runs/v03')
        enable(cls.book)

    def driver(self, gap=132, delay=65, act=314):
        m = fixture()
        m.r[m.me+114] = 2
        m.r[m.them+114:m.them+116] = act.to_bytes(2,'little')
        m.r[m.them+24] = gap
        d = SealDriver(m,self.book)
        d.name = 'low_seal'
        d.frames = delay
        d.seal_hit = (0,m.face())
        return d

    def test_clock_and_separate_observations(self):
        d = self.driver()
        self.assertEqual(len(self.book.seal_clock),152)
        self.assertIsNone(d.poll())
        self.assertEqual(d.wake,52)
        _,legal,_ = d.observe()
        self.assertEqual(d.ctx,'seal-0-1')
        self.assertTrue(legal[INDEX['wake_low_seal']])
        d.choose(INDEX['wake_low'])
        self.assertEqual(d.current.pad[:5],[128]*3+[0]*2)
        d.memory.see(36,52,15)
        self.assertEqual(d.memory.counts['seal'].sum(),1)
        self.assertNotIn('ten',d.memory.counts)
        self.assertNotIn('wake',d.memory.counts)

    def test_no_blind_chase(self):
        for params in (dict(act=69),dict(delay=66),dict(gap=139)):
            with self.subTest(params=params):
                d = self.driver(**params)
                d.poll()
                self.assertEqual(d.wake,0)
                self.assertFalse(d.ten_game)

    def test_requires_damage_act_and_rush(self):
        for name in ('low_seal','wake_low_seal'):
            for hits in (PREFIX, PREFIX[:2]+((178,0),), PREFIX[:2]+((179,3),), PREFIX[-1:]):
                d = self.driver(act=0)
                d.name, d.seal_hit = name, None
                m = d.m
                def step(hit):
                    m.r[m.me+114],m.r[m.them+0x1b1] = hit
                    m.r[m.them+0x138] -= 1
                m.step = step
                for hit in hits:
                    d.tick(hit)
                self.assertEqual(d.seal_hit is not None,hits==PREFIX)
                m.step = lambda _: None
                m.r[m.them+114] = 69
                d.tick(0)
                self.assertIsNone(d.seal_hit)
