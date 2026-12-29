import unittest
from unittest.mock import patch

import numpy as np
from reach_c import ReachDriver, starter
from seal_wake import enable
from strategy import Book, INDEX, NAMES, ROOT
from test_punish import fixture
from lab import mask, flip


class RangeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.book=Book(ROOT/'runs/v03')
        enable(cls.book)

    def make(self,gap,act=0):
        m=fixture()
        m.r[m.me+114]=0
        m.r[m.them+114:m.them+116]=act.to_bytes(2,'little')
        m.r[m.them+24]=gap
        return m

    def test_no_conversion_on_block_air_or_wake(self):
        for act in (7,30,36,307):
            self.assertFalse(starter(self.make(60,act),'poke'))
        m=self.make(60)
        m.r[m.them+38]=5
        self.assertFalse(starter(m,'poke'))
        self.assertFalse(starter(self.make(34),'quick'))
        self.assertFalse(starter(self.make(107,46),'poke'))
        self.assertFalse(starter(self.make(91,0),'poke'))
        self.assertEqual(starter(self.make(91,46),'poke'),'2C')

    def test_6a_requires_hit_and_correct_act(self):
        for rev in (False,True):
            for vote,gap,act in [('quick',46,98),('poke',58,106)]:
                for actual in (act,99,None):
                    m=self.make(gap)
                    if rev:
                        m.r[m.me+24],m.r[m.them+24]=gap,0
                    d=ReachDriver(m,self.book)
                    d.observe()
                    self.assertEqual(d.choose(INDEX[vote]),mask('5C' if act==98 else '2C'))
                    for _ in range(10):
                        d.poll()
                    if actual:
                        m.r[m.me+114]=actual
                        m.r[m.them+0x138]-=8
                        m.r[m.them+0x1b1]=1
                    fwd=flip(mask('6A')) if rev else mask('6A')
                    self.assertEqual(d.poll(), fwd if actual==act else 0)

    def test_original_probability_is_not_relabelled(self):
        from single_live import pick
        d=ReachDriver(self.make(58),self.book)
        probs=np.zeros(len(NAMES))
        probs[INDEX['poke']]=1
        with patch('single_live.predict',return_value=(probs,0)):
            k,_,record=pick(d,None,np.random.default_rng(98))
        self.assertEqual(k,mask('2C'))
        self.assertEqual(record['action'],'poke')
        self.assertEqual(record['starter'],'2C')
        self.assertEqual(record['source'],'range_confirm')

    def test_throw_fallback_needs_real_grounded_c(self):
        for act,height,combo,expect in [(98,0,1,True),(98,30,1,False),
                                         (208,0,0,False),(98,0,0,False),(99,0,1,False)]:
            m=self.make(32,53)
            d=ReachDriver(m,self.book)
            d.observe()
            d.choose(INDEX['throw'])
            def contact(_):
                m.r[m.them+38]=height
                m.r[m.them+0x138]-=9
                m.r[m.them+0x1b1]=combo
                m.r[m.me+114]=act
            m.step=contact
            d.tick(mask('6C'))
            self.assertEqual('throw_became_close_c' in d.events,expect)
            if expect:
                self.assertEqual([d.poll() for _ in range(4)],[0,0,0,mask('6A')])
