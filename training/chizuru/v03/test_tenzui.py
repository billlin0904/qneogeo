import unittest

import numpy as np
from tenzui import TenzuiDriver, FOLLOW, attach
from strategy import ROOT, Book, INDEX, NAMES
from test_punish import fixture
from lab import flip


class TenzuiChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.book = Book(ROOT/'runs/v03')
        attach(cls.book)

    def driver(self):
        m = fixture()
        m.r[m.me+0x1e2] = 0
        m.r[m.them+114] = 0
        d = TenzuiDriver(m,self.book)
        d.name = 'poke'
        def simulator(key):
            m.r[m.me+114],m.r[m.them+0x1b1] = key
            m.r[m.them+0x138] -= 1
        m.step = simulator
        return d

    def test_follow_requires_contiguous_three(self):
        for acts in ([(98,1),(212,2),(142,0)],[(99,1),(212,2),(142,3)],
                     [(98,1),(212,2),(142,1)],[(142,3)]):
            d = self.driver()
            for hit in acts:
                d.tick(hit)
            self.assertFalse(d.follow)

    def test_follow_face_and_abort(self):
        for reverse in (True,False):
            d = self.driver()
            if reverse:
                d.m.r[d.m.me+24] = 99
            for hit in [(98,1),(212,2),(142,3)]:
                d.tick(hit)
            for key in FOLLOW[:-1]:
                self.assertEqual(d.poll(),flip(key) if reverse else key)
            d.m.r[d.m.me+114] = 0
            self.assertIsNone(d.poll())
            self.assertFalse(d.follow)

    def test_new_wake_is_separate(self):
        d = self.driver()
        self.assertEqual(len(self.book.ten_clock),152)
        self.assertEqual(len(self.book.tables),24)
        d.ten_game, d.wake = 'ten-0-0', 40
        _,legal,prior = d.observe()
        self.assertEqual(legal.sum(),7)
        self.assertTrue(all(NAMES[i].startswith('wake_') for i in np.flatnonzero(legal)))
        self.assertFalse(legal[INDEX['wake_low_seal']])
        self.assertFalse(prior[~legal].any())
        d.memory.start(d.ctx,self.book.tables[d.ctx],40)
        d.memory.see(36,41,0)
        d.observe()
        self.assertGreater(d.last_game['lam'],0)
        self.assertNotIn('wake',d.memory.counts)

    def test_wake_excludes_tech_roll(self):
        d = self.driver()
        m = d.m
        d.follow_face = True
        m.r[m.me+114] = 21
        m.r[m.them+114] = 69
        m.r[m.them+24] = 87
        d.arm_wake(36)
        self.assertEqual(d.wake,0)
