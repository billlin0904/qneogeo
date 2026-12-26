"""Check branch outcomes and audit actual actions, including throw follow-up deduplication."""
from pathlib import Path
import csv,collections as co,itertools as it,hashlib
import unittest
from types import SimpleNamespace as NS
from clark_confirm import bad_spacing,jab_hit
from test_counter16 import Check
from roll import orient
root=Path(__file__).resolve().parent
lab=root/'clark_lab'
old=root.parent/'v16'/'clark-probe-20261226-174548'
def read(file):
    with file.open(encoding='utf-8-sig') as f:
        return [{k:int(v) if v.lstrip('-').isdigit() else v for k,v in r.items()} for r in csv.DictReader(f)]
def branch(game,frame):return read(lab/f'branch-{game}-{frame}.csv')
def damage(b):
    return [(x['frame'],x['d'],x['enemy']) for prev,x in zip(b,b[1:]) if x['enemy']<prev['enemy']]
def grabs(b):
    return [(x['frame'],x['p'],prev['action']) for prev,x in zip(b,b[1:]) if 400<=x['d']<500 and prev['d']<400
            and (prev['d'],x['d'],x['p'])!=(382,435,142)]
def metrics(b):
    out=co.Counter(grab=len(grabs(b)))
    for act,grp in it.groupby(b,lambda x:x['d']):
        part=list(grp)
        key={108:'farD',117:'jumpD',123:'jumpD',209:'head'}.get(act)
        if not key:continue
        out[key]+=1
        out[key+'_hit']+=int(b[max(0,part[0]['frame']-2)]['enemy']>part[-1]['enemy'])
    out['rush']=sum('rush161:jump' in x['events'] for x in b)
    out['hold']=sum('spacing161:hold' in x['events'] for x in b)
    return out
def audit():
    results=read(old/'rounds.csv')
    keys='grab jumpD jumpD_hit farD farD_hit head head_hit'.split()
    oldt,newt=co.Counter(),co.Counter()
    with (lab/'comparison.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow('round seed old_hp old_enemy new_hp new_enemy frames hold rush'.split()+[s+k for s in ('old_','new_') for k in keys]+['new_grabs','state_sha256'])
        for a in results:
            i=a['round']
            b=read(lab/f'new-{i}.csv')
            m=metrics(b)
            assert b[-1]['frame']==len(b)<8500 and a['seed']==9823+i
            assert min(b[-1]['hp'],b[-1]['enemy'])==0
            w.writerow([i,a['seed'],a['daimon_hp'],a['clark_hp'],b[-1]['hp'],b[-1]['enemy'],len(b),m['hold'],m['rush'],
                        *[a[k] for k in keys],*[m[k] for k in keys],grabs(b),hashlib.sha256((old/f'{i+99}.state').read_bytes()).hexdigest()])
            oldt.update({k:a[k] for k in keys});newt.update(m)
    print('original',dict(oldt),'updated',dict(newt))
class ClarkChecks(unittest.TestCase):
    def test_spacing(self):
        def h(p,g,h):return [(0,0,p,x,0,103,103) for x in (h,h,h,g)]
        self.assertTrue(bad_spacing(h(2,96,88)))
        self.assertFalse(bad_spacing(h(1,119,133)))
        self.assertFalse(bad_spacing(h(117,102,98)))
    def test_jab_gate(self):
        before=(0,80,0,32,0,80,99)
        for gap,act,own,hp,want in [(52,256,80,91,True),(53,256,80,91,False),(33,36,80,98,False),(33,0,80,99,False),(33,256,78,91,False)]:
            self.assertEqual(jab_hit(NS(hist=[before,(0,80,act,gap,0,own,hp)])),want)
    def test_air_punish(self):
        b=branch(5,1458)
        self.assertEqual([a for _,a,_ in damage(b)][:4],[123,80,209,156])
        self.assertEqual((b[-1]['hp'],b[-1]['enemy']),(82,0))
        self.assertEqual(damage(branch(3,1437)),[(1509,123,0)])
    def test_three_rolls(self):
        for i,f in ((1,675),(10,478),(10,845),(1,706),(10,509),(10,876)):
            b=branch(i,f)
            self.assertFalse(grabs(b))
            if f in (706,509,876):
                self.assertEqual([a for _,a,_ in damage(b)][:3],[80,209,155])
    def test_no_unsafe_cancel(self):
        for i,f in ((5,1003),(10,161),(10,1648)):
            b=branch(i,f)[:50]
            self.assertIn(80,[x['d'] for x in b])
            self.assertNotIn(209,[x['d'] for x in b])
            self.assertFalse(any(x['pad'] in (98,162) for x in b))
        tests=read(lab/'contact.csv')
        self.assertEqual(len(tests),108)
        self.assertTrue(any(x['route']=='jump' and x['jab'] and not x['jab_hit'] for x in tests))
        for x in tests:
            if not x['jab_hit'] or x['jab_gap']>52:
                self.assertFalse(x['head_key'] or x['finish-act'])
            if x['head_key']:
                self.assertTrue(x['head_hit'])
                self.assertEqual(x['finish-act'],155+x['stock'])
    def test_whole_games(self):
        for i in (3,5):
            b=read(lab/f'new-{i}.csv')
            j=next(j for j,x in enumerate(b) if 'rush161:jump' in x['events'])
            self.assertEqual([a for _,a,_ in damage(b[j:])][:4],[123,80,209,156])
if __name__=='__main__':
    audit()
    unittest.main()

