import unittest
from policy import *
from challenge import menu,MENU
from options import BOOK

class Table(unittest.TestCase):
    def setUp(self):
        self.v=catalogue(ROOT/'runs/v01/check')
    def test_coverage(self):
        assert set(self.v)==set(ROUTES)
        assert all(self.v[n]==list(range(38)) for n in ('low_seal','seal','wall_seal'))
        assert not self.v['slide'] and 'slide' not in NAMES
        assert len(self.v['formation'])==16
    def test_bcd(self):
        self.assertEqual(bcd(0x24),24)
        self.assertEqual(bcd(0x60),60)
        r=bytearray(65536);self.assertEqual(hp(r,0x8100),1)
        r[0x8238]=255;self.assertEqual(hp(r,0x8100),0)
    def test_mirror(self):
        for pads,_ in BOOK.values():
            self.assertTrue(all(flip(flip(x))==x for x in pads))
        self.assertEqual(flip(160),96)
    def test_gate(self):
        m=Match.__new__(Match)
        m.me=0x8100;m.them=0x8300;m.r=bytearray(65536)
        m.r[0x8118]=111;m.r[0x8318]=143;m.r[0x8370]=2
        m.r[0x8238]=m.r[0x8438]=103
        def allowed():return {n for n,x in zip(NAMES,choices(m,self.v)) if x}
        self.assertFalse(allowed()&{'seal','low_seal','formation','wall_seal'})
        m.r[0x82e2]=1
        self.assertTrue({'seal','low_seal'}<=allowed())
        opt=Option(m,'seal')
        for _ in range(11):self.assertIsNotNone(opt.next(m))
        self.assertIsNone(opt.next(m))
        self.assertTrue(opt.cancelled)
        m.r[0x84d7]=1
        self.assertFalse(allowed()&set(ROUTES))
    def test_menu(self):
        self.assertEqual(MENU[-9:],'rrrrrrd_a')
        self.assertEqual(menu()[-16:], [1]*4+[0]*12)
    def test_mask(self):
        allowed=torch.zeros(2,len(NAMES),dtype=torch.bool)
        allowed[:,1]=True
        z,_=Net()(torch.zeros(2,16,26),allowed)
        self.assertTrue((z.softmax(1)[:,1]==1).all())

if __name__=='__main__':unittest.main()
