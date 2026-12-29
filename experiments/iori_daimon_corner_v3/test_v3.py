"""Offline regression checks for the v3 candidate. Replays one real FBNeo branch."""
import unittest
from types import SimpleNamespace
from evaluate import HERE,ref,options,COLS,lab,trial,json
from corner_ab import CornerAB,adapt,BUDGET
from escapes import Observation

class Checks(unittest.TestCase):
    def test_policy(self):
        brain=CornerAB(29164)
        source=json.loads((HERE/'tables/policy.json').read_bytes())['source']
        self.assertEqual(source,ref.sha(HERE/'final_fit.csv'))
        for key,t in brain.games.items():
            self.assertLess(abs(t['gap']),1e-7)
            self.assertEqual(t['actions'],options(key))
            self.assertEqual(set(t['actions']).intersection({'gc10','gc11'}),
                             {'gc10','gc11'} if key.startswith('jd') and key.endswith('_1') else set())
            for col in range(len(COLS)):
                m=adapt(t,[40.0*int(j==col) for j in range(len(COLS))])
                self.assertAlmostEqual(sum(m['pi']),1.0)
                self.assertLessEqual(m['weight']*m['risk'],BUDGET+1e-7)

    def test_observations(self):
        p=CornerAB(7)
        for _ in range(2):
            p.pending_ab=('jd_far_1',0,Observation('jd_far_1'))
            for a in (123,123,13,21,209):p.update_ab(SimpleNamespace(animation=a))
        self.assertEqual(p.ab_counts['jd_far_1'],[1.85,0,0,0,0])
        self.assertEqual(p.ab_counts['jd_near_1'],[0.]*5)
        self.assertGreater(adapt(p.games['jd_far_1'],p.ab_counts['jd_far_1'])['weight'],0)
        self.assertEqual(p.seen,2)

    def test_confirm_route(self):
        r=next(x for x in ref.rows(HERE/'cases/states.csv') if x['case']=='a-02-1427.state')
        with lab() as c:
            record=trial(c,r,'gc10','heavy')
        self.assertEqual((record['combo'],record['dealt'],record['taken']),(1,29,0))
        self.assertEqual([h[1] for h in json.loads(record['damage'])],[98,179,142,146,150])

    def test_holdout(self):
        rows=ref.rows(HERE/'final_check.csv')
        self.assertEqual(len(rows),133)
        self.assertEqual(len(ref.rows(HERE/'final_fit.csv')),745)
        for name in ('gc10','gc11'):
            group=[x for x in rows if x['action']==name]
            self.assertEqual(len(group),23)
            self.assertEqual(sum(x['case'].startswith('holdout-04-') for x in group),11)
            self.assertTrue(all(int(x['cross']) and x['taken']=='0' and x['escaped']=='1' and x['press']=='0' for x in group))
        shot=next(x for x in rows if x['case']=='holdout-04-1113.state' and x['action']=='rollC')
        self.assertEqual((shot['rolled'],shot['cross'],shot['taken'],shot['spent']),('1','25','0','0'))

if __name__=='__main__':unittest.main()
