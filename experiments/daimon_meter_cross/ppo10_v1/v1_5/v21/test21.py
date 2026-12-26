"""Boundary, arbitration and paired regression checks before the official schedule."""
import engine18
import csv,gzip,json
from live21 import brake,skip,signal,Live,Reply
from live20 import Live as Old
from freeze21 import B,V20,baseline
from test20 import test as prior_test

def regression():
    with (B/'human/replay.csv').open() as f:
        z=list(csv.DictReader(f))
    assert len(z)==40 and sum(int(x['frames']) for x in z)==75438
    assert all(x['state_exact']==x['frames']==x['action_exact']==x['pad_exact'] for x in z)
    def read(folder):
        with (folder/'human/paired.csv').open() as f:
            return list(csv.DictReader(f))
    old=read(V20);new=read(B)
    assert len(old)==len(new)==242
    for a,b in zip(old,new):
        assert all(b[k]==a[k] for k in a if k.startswith('old_') or k in ('round','kind','point','start','sha','seed','act','gap')),(a['round'],a['point'])
    assert sum('send20:punish' in z['events'] for z in new if z['kind']=='6B')>0
    print('40 rounds, 242 matched states, seeds and prefix inputs verified')

def main():
    prior_test()
    baseline()
    assert Live.begin20 is Old.begin20 and Live.learn20 is Old.learn20
    for g in range(769):
        assert brake(g)==(g>=87)
        for p in (0,2,17,97,236):
            for cool in (0,14):
                if g<=86:assert not skip(g,cool,p,9)
    assert skip(87,14,0,0) and skip(87,0,2,0)
    assert signal(15,0,108,210,0)=='chizuru' and not signal(15,0,108,211,0)
    for ch,p in ((7,140),(9,108),(11,161),(14,158),(20,169),(24,170),(27,153),(34,115),(36,172)):
        assert signal(ch,0,p,97,0)
    assert not signal(0,0,236,94,0) and not signal(0,0,108,94,0)
    assert not signal(3,1,161,85,0)
    assert not signal(15,0,236,94,0)
    paths=sorted((B/'smoke').glob('*.json'))
    assert len(paths)==12
    n=0
    for p in paths:
        meta=json.loads(p.read_bytes())
        with gzip.open(p.with_suffix('.csv.gz'),'rt') as f:
            rows=list(csv.DictReader(f))
        assert len(rows)==meta['frames']
        for j,r in enumerate(rows):
            if 'stop20:' in r['events'] or 'skip20:' in r['events']:
                assert abs(int(rows[j-1]['dx'])-int(rows[j-1]['px']))>=87
            if 'priority21:' in r['events']:
                assert 'pick20:' not in r['events']
                n+=1
    assert n>0
    print('12 smoke games, priority seen',n)
    regression()
    print('TESTS PASSED')
if __name__=='__main__':main()
