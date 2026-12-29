import unittest,csv
from strategy import *
from train_ppo import draw,coverage

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.book=Book(ROOT/'runs/v03')
        with (cls.book.folder/'grid/branches.csv').open() as f:cls.data=list(csv.DictReader(f))
    def test_grid(self):
        self.assertEqual(len(self.data),8144)
        self.assertEqual(len({r['state'] for r in self.data}),120)
        self.assertEqual(len(set(NAMES)),53)
        self.assertNotIn('slide',NAMES)
        self.assertNotIn('jc_214',NAMES)
        self.assertNotIn('link_2A_A',NAMES)
    def test_combo(self):
        for name,n,peak in [('link_2A_direct',12,3),('link_2C6A_A',6,5),('link_5C_A',6,4),('jc_formation_d',6,9)]:
            selected=[r for r in self.data if r['action']==name]
            hit=[r for r in selected if r['response']=='hitguard']
            self.assertEqual(len(hit),n)
            self.assertTrue(all(int(r['peak'])>=peak and int(r['spent']) for r in hit))
            guard_=[r for r in selected if r['response']=='stand']
            self.assertEqual(len(guard_),n)
            self.assertTrue(all(int(r['stopped']) and not int(r['spent']) for r in guard_))
    def test_norito(self):
        a=plan('nor_A_18_stop')[0];b=plan('nor_A_22_stop')[0]
        self.assertEqual(a[:17],b[:17])
        self.assertEqual(a[17],b[21])
        self.assertNotEqual(a[17],b[17])
        with self.assertRaises(AssertionError):plan('nor_A_18_D')
        for name in ['nor_B_18_D','nor_A_18_C']:
            g=[r for r in self.data if r['action']==name and r['context']=='jump-1-0' and r['response']=='hitguard']
            self.assertEqual(len(g),6)
            self.assertTrue(all(r['follow']=='1' and r['peak']=='2' for r in g))
    def test_wake(self):
        for name,response,n in [('wake_hopD','low',3),('wake_low_seal','stand',3),('wake_low','stand',2)]:
            g=[r for r in self.data if r['action']==name and r['response']==response]
            self.assertEqual(len(g),12 if name=='wake_low_seal' else 24)
            self.assertTrue(all(int(r['peak'])==n for r in g))
        self.assertTrue(all(r['spent']=='0' for r in self.data if r['action']=='wake_low_seal' and r['response']=='low'))
        self.assertTrue(all(r['throw']=='1' for r in self.data if r['action']=='wake_tick6C' and r['response']=='low'))
    def test_masks(self):
        for k,t in self.book.tables.items():
            if k.endswith('-0'):
                self.assertFalse(set(t['actions'])&{'low_seal','link_2A_direct','jc_formation_d','wake_formationB_low','direct'})
            if '-0-' in k:self.assertNotIn('link_2C6A_A',t['actions'])
            self.assertLess(t['gap'],1e-6)
            for counts in np.eye(len(t['columns']))*6:
                p,m,g=blend(t,counts,np.ones(len(t['p']),bool))
                self.assertLessEqual(max((p-m)@t['M']),EPS+1e-9)
                self.assertAlmostEqual(m.sum(),1.)
    def test_bayes(self):
        mem=Memory();k='jump-0-1';t=self.book.tables[k]
        legal=np.ones(len(t['p']),bool)
        p,m,g=mem.infer(k,t,legal)
        self.assertEqual(g['lam'],0.)
        mem.start(k,t,0);mem.see(260,2,0)
        self.assertEqual(mem.updates,0)
        mem.see(35,3,0);mem.see(30,4,0)
        self.assertEqual(mem.updates,1)
        mem.start(k,t,0);mem.see(35,6,0)
        self.assertAlmostEqual(mem.counts['jump'][1],1.85)
        self.assertGreater(mem.infer(k,t,legal)[2]['shift'],0)
        self.assertEqual(Memory().updates,0)
    def test_mixture(self):
        torch.set_num_threads(1)
        n=Model(True);legal=torch.zeros((2,N),dtype=torch.bool);legal[:,:2]=True
        prior=torch.zeros(2,N);prior[0,0]=MIX
        p,v=n(torch.zeros(2,16,26),legal,prior)
        self.assertFalse(p[:,2:].any());self.assertTrue(torch.allclose(p.sum(1),torch.ones(2)))
        self.assertAlmostEqual(float(p[0,0]),float(p[1,0])*(1-MIX)+MIX,places=6)
    def test_coverage(self):
        x=torch.zeros(1,16,26);x[0,-1,0]=.24
        legal=torch.zeros(1,N,dtype=torch.bool)
        p=torch.zeros(1,N);p[0,INDEX['sweep']]=.01
        self.assertEqual(float(coverage(x,legal,p)),0)
        legal[0,INDEX['sweep']]=True
        self.assertGreater(float(coverage(x,legal,p)),0)
        x[0,-1,23]=1
        self.assertEqual(float(coverage(x,legal,p)),0)
        x[0,-1,23]=0;p[0,INDEX['sweep']]=.25
        legal[0,INDEX['seal']]=True
        self.assertEqual(float(coverage(x,legal,p)),0)
        x[0,-1,6]=1
        self.assertGreater(float(coverage(x,legal,p)),0)
if __name__=='__main__':unittest.main()
