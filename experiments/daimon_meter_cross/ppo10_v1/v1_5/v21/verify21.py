"""Audit the finished delivery or verify the sealed files without rewriting."""
from freeze21 import check,digest,B,R
from humanstats21 import read,nsum,count
from collections import Counter
from pathlib import Path
import re,sys,json,hashlib

def main():
    check()
    games=read(R/'games.csv')
    ranks=read(R/'ranking.csv')
    openings=read(R/'openings.csv')
    s=json.loads((R/'overall.json').read_text())
    versions=('v19','v20','v21')
    assert len(games)==5100 and [int(z['id']) for z in games]==list(range(5100))
    assert len(ranks)==51 and all(int(r['n'])==100 for r in ranks)
    assert len(openings)==50 and all(int(r['n'])==102 for r in openings)
    assert {int(r['seed']) for r in openings}==set(range(170000,170050))
    assert len(set((z['seed'],z['side'],z['cpu'],z['ex']) for z in games))==5100
    for v in versions:
        m=s['metrics'][v]
        col=v if v!='v21' else 'outcome'
        assert m['w']==sum(z[col]=='W' for z in games)==nsum(ranks,v)==nsum(openings,v)==m['p1']+m['p2']
        assert m['w']+m['l']+m['draw']==5100
        if v=='v21':continue
        rec=s['difference'][v]
        assert rec['n']==s['metrics']['v21']['w']-m['w']==nsum(ranks,v+'_delta')==nsum(openings,v+'_delta')
        assert rec['gain']==nsum(ranks,v+'_gained') and rec['lost']==nsum(ranks,v+'_lost')
        assert all(z[col]==z['outcome'] for z in games if not int(z[v+'_first']))
        by=[z for z in read(R/'first_by_form.csv') if z['ref']==v]
        assert nsum(by,'delta')==rec['n'] and nsum(by,'n')==rec['changed']
    arb=read(R/'arbitration.csv')
    assert not any(int(z['gap'])<87 for z in arb if z['kind'] in ('brake','skip'))
    assert all(nsum(games,k)==sum(r['kind']==k for r in arb) for k in ('priority','skip','brake'))
    assert nsum(games,'picks')==len(read(R/'decisions.csv'))==s['evidence'][-1]['picks']
    assert nsum(games,'sends')==len(read(R/'execution.csv'))
    assert nsum(games,'observations')==len(read(R/'observations.csv'))
    assert max(x['risk'] for x in s['evidence'])<=.040001
    replay=read(B/'human/replay.csv')
    assert len(replay)==40 and all(nsum(replay,k)==75438 for k in ('frames','pad_exact','action_exact','state_exact'))
    pairs=read(R/'human_comparison.csv')
    assert Counter(r['kind'] for r in pairs)==dict(jab=83,throw=79,**{'6B':80})
    assert len(set((z['round'],z['point'],z['kind']) for z in pairs))==242
    assert all(z['v20_loss6']==z['v21_loss6'] for z in pairs if z['kind']=='6B')
    assert len(read(R/'throw_changes.csv'))==8
    for v in ('v19','v20','v21'):
        throws=[z for z in pairs if z['kind']=='throw']
        assert all(not (int(z[v+'_grab']) and int(z[v+'_miss'])) for z in throws)
    assert [(count(throws,v+'_grab'),count(throws,v+'_miss')) for v in versions]==[(37,42),(35,9),(35,15)]
    good={f"{int(z['id']):04d}" for z in games if z['outcome']!='W'}
    run=B/'runs'
    assert {p.stem for p in run.glob('*.state')}==good
    assert len(list(run.glob('*.json')))==len(list(run.glob('*.csv.gz')))==5100
    assert not list(run.glob('*.part')) and not list(R.glob('*.part'))
    assert (R/'comparison.png').read_bytes().startswith(b'\x89PNG')
    for f in (B/'summary.md',B/'README.md'):
        txt=f.read_text(encoding='utf-8')
        assert all((B/target).is_file() for target in re.findall(r'\]\(([^)]+)\)',txt))
        assert '\ufffd' not in txt
    manifest=R/'artifacts.sha256'
    files=[p for root in (B,R,B/'human') for p in root.iterdir() if p.is_file() and p!=manifest and p.suffix in ('.py','.ps1','.md','.png','.csv','.json','.txt','.gz')]
    if '--check' not in sys.argv:
        manifest.write_text(''.join(digest(p)+'  '+p.relative_to(B).as_posix()+'\n' for p in sorted(files)),encoding='utf-8')
    lines=manifest.read_text(encoding='utf-8').splitlines()
    assert len(lines)==len(files)
    for line in lines:
        sha,p=line.split('  ',1)
        assert digest(B/p)==sha,p
    print('VERIFIED 5100 games, 51 forms, 50 paired seeds,',len(good),'non-win states, 40 human rounds, 242 branches')
    print(len(lines),'artifacts',digest(manifest))
if __name__=='__main__':main()
