"""Offline payoff checks. No game, ROM, or live policy required."""
import json,hashlib,sys
from profiles17 import B,read
from schema17 import ROWS,COLS,form
def verify_cache():
    for i in range(6):
        a=(B/'results'/f'table-{i:02}.csv').read_bytes()
        b=(B/'logs'/f'recheck-{i:02}.csv').read_bytes()
        if a!=b:
            diff=[(j,r,t) for j,(r,t) in enumerate(zip(a.splitlines(),b.splitlines())) if r!=t]
            raise ValueError((i,len(a),len(b),len(diff),diff[:2]))
    print('Reproduced all 7140 transition rows.')
def tests():
    bank=json.loads((B/'jump17.json').read_text())['bank']
    data=read('table')
    assert len(data)==7140
    seen=set()
    for row in data:
        st=row['stock'];side=row['side'];key=form(row['ch'],row['ex'])
        a,b=ROWS.index(row['row']),COLS.index(row['reply'])
        assert (key,st,side,a,b) not in seen
        seen.add((key,st,side,a,b))
        raw=bank[key][str(st)]['raw'][side][a][b]
        assert raw==float(row['utility'])
        assert raw==max(0,min(1,.5+(row['dmg']-row['cost']-3*row['spent'])/104))
        if row['head_key']:assert 0<row['jab_f']<row['head_key']
    assert len(bank)==51
    for cfg in bank.values():
        for st in ('0','1'):
            z=cfg[st]
            p,q=z['pi'],z['dual']
            assert min(p+q)>-1e-8 and max(abs(sum(x)-1) for x in (p,q))<1e-7
            m=z['matrix'];u,v=z['raw']
            assert all(m[i][j]==(u[i][j]+v[i][j])/2 for i in range(5) for j in range(7))
            floor=min(sum(a*t for a,t in zip(p,col)) for col in zip(*m))
            cap=max(sum(b*t for b,t in zip(q,row)) for row in m)
            assert abs(cap-floor)<1e-7 and abs(z['floor']-floor)<1e-7
    print('Validated 51 forms, 102 minimax certificates, 7140 payoffs.')
def imports(arm):
    sources=json.loads((B/'results'/f'imports-{arm}.json').read_text())
    other='v17' if arm=='base' else 'v16_1'
    for k,h in sources.items():
        if f'/{other}/' in k:assert k.split('/')[-1] in ('headless.py','inventory17.py')
        if k.startswith('project/'):
            f=B.parents[4]/k[8:]
            assert hashlib.sha256(f.read_bytes()).hexdigest()==h,(arm,k)
    print('Checked local dependencies',arm)
if __name__=='__main__':
    tests()
    if '--recheck' in sys.argv:verify_cache()
    if '--imports' in sys.argv:
        imports('base');imports('new')

