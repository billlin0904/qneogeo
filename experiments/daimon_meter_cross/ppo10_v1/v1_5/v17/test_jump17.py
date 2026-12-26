import unittest
from types import SimpleNamespace as NS
from profiles17 import read
from policy17 import *
from base12 import Band
from neutral17 import observe
from link17 import Link
from clark_confirm import jab_hit
from test_counter16 import Check
class Tests(unittest.TestCase):
    def test_grid(self):
        all_rows=read('table')
        self.assertEqual(len(all_rows),7140)
        self.assertEqual(len({(z['ch'],z['ex'],z['stock'],z['side'],z['row'],z['reply']) for z in all_rows}),7140)
        for z in all_rows+read('check'):
            if z['head_key']:
                self.assertTrue(0<z['jd_f']<z['jab_f']<z['head_key'])
            if z['complete']:
                self.assertEqual(z['act'],155+z['stock'])
                self.assertGreater(z['dmg'],30)
    def test_holdout(self):
        rows=read('check')
        self.assertEqual(len(rows),816)
        self.assertEqual(len({(z['ch'],z['ex'],z['side'],z['stock']) for z in rows if z['complete'] and z['reply']=='idle' and z['row']=='early'}),204)
        self.assertFalse(any(z['head_key'] or z['spent'] for z in rows if z['reply']=='retreat'))
    def test_all_games(self):
        self.assertEqual(len(table()),51)
        changed=0
        for k,v in table().items():
            for st in (0,1):
                entry=v[str(st)]
                b=Band(entry)
                self.assertLess(max(b.m@entry['dual'])-min(b.n@b.m),1e-7)
                for label in (None,0,0,0,0,1,5,6):
                    b.see(label)
                    a,n,bp,r,pi=blend(entry,st,b,.5)
                    self.assertLessEqual(r,.040001)
                    self.assertIn(a,ROWS)
                    changed+=int(max(abs(pi-b.pi))>1e-6)
                self.assertEqual(b.total,7)
                self.assertGreater(b.q[0],b.q[1])
                self.assertGreater(b.lam,0)
        self.assertGreater(changed,0)
    def test_reaction(self):
        self.assertEqual([observe(p,21) for p in (0,22,2,46,123,80,51)],list(COLS))
        self.assertIsNone(observe(0,5))
        self.assertEqual(observe(256,20),'censored')
    def test_causal(self):
        for st in (0,1):
            for sign in (-1,1):
                for hit,blocked,hurt,gap in ((False,False,False,46),(True,True,False,46),(True,False,True,46),(True,False,False,55),(True,False,False,46)):
                    a=Link('early',sign,17,12,52)
                    self.assertEqual(a.step(0,0,80,0,False,False,st,sign),144 if sign==1 else 80)
                    a.n=51;a.hit=29
                    a.step(80,36 if blocked else 256,gap,0,hurt,hit,st,sign)
                    self.assertEqual(bool(a.keys),hit and not blocked and not hurt and gap<=52)
                    if a.keys:self.assertEqual(a.end,'hell' if st else 'tenchi')
    def test_threshold(self):
        for name,v in table().items():
            ch,ex=map(int,name.split('-'))
            env=NS(p=NS(character=ch),r={0x82d7:ex,0x84e2:1})
            for i in (0,1):
                env.hist=[(0,80,0,35,0,100,85),(0,80,256,v['1']['reach']+i,0,100,80)]
                self.assertEqual(jab_hit(env),not i)
if __name__=='__main__':unittest.main(verbosity=2)

