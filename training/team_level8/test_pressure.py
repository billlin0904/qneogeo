"""Regression tests for the team P1 pressure adapter."""
import unittest
from test_iori_defense import ram
from iori_defense import (IoriDefense, JOE, MARY, ROBERT, LEFT, RIGHT, DOWN,
                          A, B, C, D)


def high(foe, act, dist, h, mine=0):
    r=ram(foe,act,dist,mine)
    r[0x8126:0x8128]=h.to_bytes(2,'little',signed=True)
    return r


class PressureTest(unittest.TestCase):
    def test_robert_dash_both_sides(self):
        for s,fwd in ((1,RIGHT),(-1,LEFT)):
            p=IoriDefense()
            p.next(ram(ROBERT,46,s*84,1),fwd)
            self.assertEqual(p.next(ram(ROBERT,46,s*78,1),DOWN|B),(fwd|C,'stop'))
            self.assertEqual(p.next(ram(ROBERT,46,s*73,1),0,DOWN),(DOWN,''))
            self.assertEqual(p.next(ram(ROBERT,46,s*71,1),0),(0,''))
        p=IoriDefense()
        p.next(ram(ROBERT,46,57),0)
        self.assertEqual(p.next(ram(ROBERT,46,64),DOWN|B),(DOWN|B,''))

    def test_footsies_and_projectile(self):
        p=IoriDefense()
        p.next(ram(ROBERT,1,153,1),RIGHT)
        self.assertEqual(p.next(ram(ROBERT,1,146,1),0),(D,'space'))
        p=IoriDefense()
        p.next(ram(ROBERT,0,190),DOWN)
        self.assertEqual(p.next(ram(ROBERT,7,190),RIGHT|A),(LEFT,'wait'))
        self.assertEqual(p.next(ram(ROBERT,7,120),RIGHT|A),(RIGHT|A,''))

    def test_robert_throw_and_block_exit(self):
        self.assertEqual(IoriDefense().next(ram(ROBERT,224,-32,424),DOWN),(RIGHT|C,'tech'))
        self.assertEqual(IoriDefense().next(ram(ROBERT,0,-33,37),DOWN|B),(LEFT|C,'grab'))
        p=IoriDefense()
        p.next(ram(ROBERT,1,69),0)
        self.assertEqual(p.next(ram(ROBERT,1,66),RIGHT),(RIGHT|C,'cutoff'))
        p=IoriDefense()
        p.next(ram(ROBERT,0,32,23),DOWN|LEFT)
        self.assertEqual(p.next(ram(ROBERT,159,32,35),DOWN|LEFT),(RIGHT|C,'grab'))

    def test_joe_roll_and_walking(self):
        p=IoriDefense()
        self.assertEqual(p.next(ram(JOE,53,25),0),(0,''))
        p.next(ram(JOE,52,6),0)
        self.assertEqual(p.next(ram(JOE,53,-18),0),(LEFT|C,'roll'))
        self.assertEqual(p.next(ram(JOE,229,-18,424),LEFT),(LEFT,''))
        p=IoriDefense()
        p.next(ram(JOE,1,65,1),RIGHT)
        self.assertEqual(p.next(ram(JOE,1,58,1),DOWN|B),(RIGHT|C,'cutoff'))
        r=ram(JOE,89,58,36)
        r[0x8100+226]=32
        self.assertEqual(IoriDefense().next(r,DOWN|B),(LEFT|DOWN,'brake'))

    def test_mary_slides_and_jump_arcs(self):
        for act in (145,146,147):
            for s,back in ((1,LEFT),(-1,RIGHT)):
                self.assertEqual(IoriDefense().next(high(MARY,act,s*100,9),back),(back|DOWN,'slide'))
        p=IoriDefense()
        p.next(ram(MARY,1,120),0)
        self.assertEqual(p.next(high(MARY,136,116,7,21),DOWN|LEFT),(RIGHT|C,'rising'))
        p=IoriDefense()
        p.next(ram(MARY,1,-134),0)
        self.assertEqual(p.next(high(MARY,137,-114,64),RIGHT),(DOWN|C,'air_throw'))
        p=IoriDefense()
        p.next(ram(MARY,1,53,1),RIGHT)
        self.assertEqual(p.next(ram(MARY,1,42,1),DOWN|B),(RIGHT|A|B,'clear'))

    def test_avoid_false_matches(self):
        for r in (ram(JOE,147,69),ram(MARY,147,69,260),ram(MARY,147,69,97),
                  high(MARY,147,69,55),ram(ROBERT,89,61,36)):
            self.assertEqual(IoriDefense().next(r,LEFT),(LEFT,''))
        for i in (0x84d7,0x82d7,0x8100+293,0x8300+293):
            r=ram(MARY,147,60)
            r[i]=1
            self.assertEqual(IoriDefense().next(r,LEFT),(LEFT,''))
