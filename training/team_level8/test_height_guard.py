import json
import unittest
from height_guard import HeightGuard, TABLE, TEAM, load_table
from test_iori_defense import ram, LEFT, RIGHT, DOWN


class TestHeightGuard(unittest.TestCase):
    def test_qualified_first_hits_on_both_sides(self):
        bank=json.loads(TABLE.read_bytes())
        self.assertEqual(len({k[:2] for k in load_table()}),51)
        for k,v in bank.items():
            ch,ex,act,stage=map(int,k.split(','))
            if stage!=1:
                continue
            for who in TEAM:
                for dx,back in ((1,LEFT),(-1,RIGHT)):
                    r=ram(ch,act,dx*max(v['minGap'],1),36)
                    r[0x8170],r[0x84d7]=who,ex
                    g=HeightGuard()
                    for _ in range(max(1,v['first'])):
                        pad=g.adjust(r,back|DOWN)
                    self.assertEqual(pad,back if v['level']=='mid' else back|DOWN,(who,k))

    def test_kim_pushback_keep_second_kick_then_stop(self):
        r=ram(18,224,86,36)
        g=HeightGuard()
        for _ in range(22):
            pad=g.adjust(r,96)
        self.assertEqual(pad,64)
        r[0x81e2]=32
        r[0x8172]=30
        for i in range(14):
            r[0x8225]=10-i if i<=10 else 255
            r[0x8318]=86 if i<11 else 114
            pad=g.adjust(r,96)
            self.assertEqual(g.stage,2)
        self.assertEqual(pad,64)
        r[0x8225]=10
        self.assertEqual(g.adjust(r,96),96)
        self.assertEqual(g.stage,3)
        r[0x8372]=88
        self.assertEqual(g.adjust(r,96),96)
        self.assertEqual(g.stage,1)

    def test_skipped_first_contact_and_low_opener(self):
        for foe,act,ex,first,late in [(0,236,0,12,20),(22,227,1,16,25),(36,159,1,7,26)]:
            g=HeightGuard()
            r=ram(foe,act,35,36)
            r[0x84d7]=ex
            for t in range(1,late+1):
                k=g.adjust(r,96)
                if t<=first:
                    self.assertEqual(k,96)
            self.assertEqual(k,96 if foe==36 else 64)

    def test_normal_guard_and_commands(self):
        r=ram(7,112,55,35)
        for pad in (0,32,64,128,1,2,96|256,128|257,144,80,512):
            self.assertEqual(HeightGuard().adjust(r,pad),pad)
        self.assertEqual(HeightGuard().adjust(r,96,True),96)
        for act in (8,18,106,270,424):
            self.assertEqual(HeightGuard().adjust(ram(7,112,55,act),96),96)
        r[0x81e2]=96
        self.assertEqual(HeightGuard().adjust(r,96),96)
        r[0x81e2]=0
        r[0x8238]=255
        self.assertEqual(HeightGuard().adjust(r,96),96)

    def test_crossup_keeps_direction_but_not_motion(self):
        r=ram(7,112,35,35)
        self.assertEqual(HeightGuard().adjust(r,160),128)
        r[0x8172]=0
        self.assertEqual(HeightGuard().adjust(r,160),160)
        r=ram(7,112,-4,35)
        r[0x8126],r[0x8326]=216,147
        self.assertEqual(HeightGuard().adjust(r,160),160)

    def test_no_sticky_hold(self):
        g=HeightGuard()
        self.assertEqual(g.adjust(ram(7,112,55,35),96),64)
        for act in (0,88,119,399):
            self.assertEqual(g.adjust(ram(7,act,55,35),96),96)
        self.assertEqual(g.adjust(ram(7,112,220,35),96),96)
        for _ in range(22):
            pad=g.adjust(ram(7,112,55,35),96)
        self.assertEqual(pad,96)
        self.assertIsNone(g.event)

    def test_stage_not_advanced_by_attack_or_idle(self):
        g=HeightGuard()
        r=ram(7,112,55,35)
        for stop in (255,255,10,9,0,255):
            r[0x8225]=stop
            g.adjust(r,96)
            self.assertEqual(g.stage,1)


if __name__=='__main__':
    unittest.main()
