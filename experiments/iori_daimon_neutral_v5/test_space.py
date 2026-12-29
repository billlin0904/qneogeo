import json,unittest
from types import SimpleNamespace as Obj
from space_game import TABLES,Space,adapt,mode,far_tech,clock,ROOT
from actions import Move,ready
def actors():
    def player(x,ch,h):
        return Obj(x=x,y=216,hp=h,character=ch,animation=30,routine=0x14a3c,hitstop=-1,contact_flags=0)
    return player(166,2,49),player(32,27,93)
class Check(unittest.TestCase):
    def test_all_lp_bounds(self):
        self.assertEqual(len(TABLES),9)
        for key,t in TABLES.items():
            for side in ['d','i']:
                cols=t['i' if side=='d' else 'd']
                rows=t['M'] if side=='d' else [[-v for v in row] for row in zip(*t['M'])]
                for target in [None]+cols:
                    z=adapt(t,side,{q:50.*(target==q) for q in cols})
                    self.assertAlmostEqual(sum(z['pi']),1.)
                    for col in zip(*rows):
                        gain=lambda vec:sum(w*v for w,v in zip(vec,col))
                        self.assertGreaterEqual(gain(z['prior']),t['v']*(1 if side=='d' else -1)-1e-7)
                        self.assertLessEqual(gain(z['prior'])-gain(z['pi']),1.5000001)
    def test_close_tech_and_attack(self):
        d,i=actors()
        self.assertTrue(far_tech(2,i,d))
        self.assertFalse(far_tech(1,i,d))
        d.x=i.x+95
        self.assertFalse(far_tech(2,i,d))
        i.animation=424;d.x=210
        self.assertFalse(far_tech(2,i,d))
    def test_hold(self):
        d,i=actors()
        for change in [dict(hitstop=3),dict(routine=0x1d130),dict(animation=262),dict(contact_flags=32),dict(y=190)]:
            d,i=actors()
            d.__dict__.update(change)
            for side in ['d','i']:
                agent=Space(side,0,self.fail)
                for _ in range(80):
                    agent.watch(d,i)
                    self.assertIsNone(agent.use(d,i,3))
    def test_roll_both_sides(self):
        for x in (11,200):
            d,i=actors();d.x=x;i.x=100
            r=Move('roll',d,i)
            self.assertEqual([r.pad(d,i) for _ in range(7)],[0]*5+[257,257])
    def test_count_and_budget(self):
        for side,act in [('d',154),('i',51)]:
            d,i=actors()
            data=[]
            agent=Space(side,108,data.append)
            for j in range(19):
                agent.watch(d,i)
                agent.use(d,i,clock(0x35))
            self.assertEqual(len(data),1)
            other=i if side=='d' else d
            other.animation=act
            for _ in range(20):agent.watch(d,i)
            self.assertEqual(agent.seen,1)
            self.assertEqual(sum(agent.h.values()),1)
            self.assertEqual(data[-1]['label'],'waveC' if side=='d' else 'roll')
    def test_urgent(self):
        d,i=actors()
        self.assertEqual(mode(d,i,11,10),'base')
        self.assertEqual(mode(d,i,10,10),'hurryD')
        self.assertEqual(mode(i,d,10,10),'hurryI')
        for k in range(3):
            for ch in 'DI':
                self.assertNotIn('cover',TABLES[f'{k}-hurry{ch}'][ch.lower()])
    def test_no_fit_overlap(self):
        a=json.loads((ROOT/'fixtures/index.json').read_text())
        self.assertFalse({160,*range(140,150)}&{z['lag'] for z in a})
    def test_regression(self):
        import csv,itertools
        for name in ('fork01','onlyD01','onlyI01','full01'):
            with (ROOT/name/'frames.csv').open() as f:t=list(csv.DictReader(f))
            self.assertLess(max(len(list(q)) for _,q in itertools.groupby(t,key=lambda z:(z['daimon_x'],z['iori_x']))),180)
            self.assertTrue(any(int(z['taken'])+int(z['dealt']) for z in t[1786:]))
            self.assertIn('0',(t[-1]['daimon_hp'],t[-1]['iori_hp']))
if __name__=='__main__':unittest.main()
