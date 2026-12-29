import unittest
from iori_defense import (IoriDefense, RYO, CLARK, ATHENA, TERRY, UP, DOWN, C, D, A, B, LEFT, RIGHT)


def ram(foe, act, distance, mine=0):
    r=bytearray(65536)
    r[0x8170],r[0x8370]=27,foe
    r[0x8172:0x8174]=mine.to_bytes(2,'little')
    r[0x8372:0x8374]=act.to_bytes(2,'little')
    r[0x8318:0x831a]=distance.to_bytes(2,'little',signed=True)
    r[0x8238]=r[0x8438]=103
    return r


class DefenseTest(unittest.TestCase):
    def test_hold_and_release_tech(self):
        policy=IoriDefense()
        for tick in range(5):
            self.assertEqual(policy.next(ram(RYO,212,-20,424 if tick<2 else 425),0)[0],RIGHT|C)
        self.assertEqual(policy.next(ram(RYO,75,28,76),0),(0,''))
        for who,act in ((ATHENA,159),(CLARK,166),(RYO,129),(TERRY,131)):
            self.assertEqual(policy.next(ram(who,act,30,424),DOWN),(DOWN,''))

    def test_roll_confirm_and_override_priority(self):
        policy=IoriDefense()
        self.assertEqual(policy.next(ram(RYO,53,16),0),(0,''))
        policy.next(ram(RYO,52,6),0)
        self.assertEqual(policy.next(ram(RYO,53,-6),0),(LEFT|C,'roll'))
        self.assertEqual(policy.next(ram(RYO,53,-12),0,DOWN),(DOWN,''))
        self.assertEqual(policy.next(ram(RYO,53,-12),0),(0,''))

    def test_clark_interception_and_jump(self):
        policy=IoriDefense()
        self.assertEqual(policy.next(ram(CLARK,161,126),LEFT),(D,'intercept'))
        self.assertEqual(policy.next(ram(CLARK,162,117,115),0),(0,''))
        r=ram(CLARK,162,-61)
        self.assertEqual(IoriDefense().next(r,0),(UP|RIGHT,'hop'))
        self.assertEqual(IoriDefense().next(ram(TERRY,162,-61),0),(0,''))

    def test_no_attack_when_locked(self):
        for pos,flag in ((0x8425,2),(0x8225,4),(0x81e2,32),(0x82d7,1),(0x8238,255),(0x8170,2)):
            r=ram(CLARK,161,125)
            r[pos]=flag
            self.assertEqual(IoriDefense().next(r,LEFT),(LEFT,''))

    def test_terry_levels(self):
        self.assertEqual(IoriDefense().next(ram(TERRY,115,87),0)[0],DOWN|LEFT)
        j=ram(TERRY,123,-64)
        j[0x8126]=60
        self.assertEqual(IoriDefense().next(j,DOWN)[0],RIGHT)

    def test_holds_only_projectile_command(self):
        policy=IoriDefense()
        r=ram(TERRY,1,-194)
        self.assertEqual(policy.next(r,A|LEFT),(A|LEFT,''))
        policy.next(r,DOWN)
        self.assertEqual(policy.next(r,A|LEFT),(RIGHT,'wait'))
        self.assertEqual(policy.next(r,A|B|LEFT),(A|B|LEFT,''))

    def test_emergency_roll(self):
        r=ram(RYO,131,68)
        self.assertEqual(IoriDefense().next(r,0),(RIGHT|A|B,'rush'))
        self.assertEqual(IoriDefense().next(ram(TERRY,131,68),0),(LEFT,'special'))

if __name__=='__main__':unittest.main()
