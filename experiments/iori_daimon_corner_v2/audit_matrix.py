"""Independently regenerate all 17,568 cells without cached trials, verify both LP sides and risk budget."""
import csv,json,random,math
from build import ROOT,ref,ROWS,HOPS,COLS,batch,ProcessPoolExecutor
from policy import mix,GAME
def reproduce(pt):return batch(pt,ROWS+HOPS[1:])
def audit():
    assert GAME['training']==ref.sha(ROOT/'actions.csv') and GAME['extra']==ref.sha(ROOT/'late.csv')
    raw=ref.rows(ROOT/'actions.csv')+ref.rows(ROOT/'late.csv')
    expected={tuple(row.values())[:5]:tuple(row.values()) for row in raw}
    assert len(expected)==len(raw)==17568
    train=ref.read(ROOT/'fit/points.json')
    assert not {pt['sha'] for pt in train}&{pt['sha'] for pt in ref.read(ROOT/'test/points.json')}
    top_loss=0
    rand=random.Random(98)
    for key,g in GAME['games'].items():
        p,q,M=g['p'],g['q'],g['M']
        assert min(p+q)>=0 and abs(sum(p)-1)<1e-8 and abs(sum(q)-1)<1e-8
        lo=min(sum(x*y for x,y in zip(col,p)) for col in zip(*M))
        hi=max(sum(x*y for x,y in zip(row,q)) for row in M)
        assert abs(lo-g['value'])<1e-7 and abs(lo-hi)<1e-7
        for j in range(500):
            h=[rand.uniform(0,6.67) for _ in COLS] if j else [0.]*6
            z=mix(key,h)
            assert j or z['pi']==p
            assert abs(sum(z['pi'])-1)<1e-9 and min(z['pi'])>=0
            loss=max(sum((x-y)*v for x,y,v in zip(p,z['pi'],col)) for col in zip(*M))
            assert loss<=1.5000001
            top_loss=max(top_loss,loss)
    diff=[]
    with ProcessPoolExecutor(max_workers=6) as pool:
        for j,items in enumerate(pool.map(reproduce,train),1):
            for row in items:
                actual=tuple(map(str,row))
                prev=expected.pop(actual[:5])
                if actual!=prev:diff.append((prev,actual))
            if j%10==0:print('checked',j,len(diff),flush=True)
    assert not expected
    result=dict(verified=len(raw),discrepancies=len(diff),examples=diff[:5],nash_games=len(GAME['games']),duality=max(g['duality_gap'] for g in GAME['games'].values()),risk_trials=500*len(GAME['games']),max_loss=top_loss)
    (ROOT/'audit_matrix.json').write_text(json.dumps(result,indent=2))
    print('AUDIT',result)
    assert not diff
if __name__=='__main__':audit()
