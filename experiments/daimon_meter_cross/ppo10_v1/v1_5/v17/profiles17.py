"""Select two validated jump D -> 2A timing variants per meter and form."""
import csv,json,collections
from pathlib import Path
B=Path(__file__).resolve().parent
def read(task):
    return [{k:int(v) if v.isdigit() else v for k,v in row.items()}
            for file in sorted((B/'results').glob(task+'-*.csv')) for row in csv.DictReader(file.read_text(encoding='utf8').splitlines())]
def profiles():
    tests=collections.defaultdict(list)
    for z in [r for r in read('sweep') if r['ch'] not in (3,37)]+read('spacing'):
        assert abs(z['gap']-z['desired'])<=6
        tests[f"{z['ch']}-{z['ex']}"].append(z)
    out={}
    assert len(tests)==51
    for form,rows in tests.items():
        assert len(rows)==len({(r['stock'],r['desired'],r['dt'],r['at']) for r in rows})==84
        assert len({r['gap'] for r in rows})==7
        cfg=out[form]={}
        for st in (0,1):
            hits=[r for r in rows if r['stock']==st and r['complete']]
            support=collections.defaultdict(list)
            for r in hits:support[r['dt'],r['at']].append(r)
            # Among the robust options at 80 and 88 choose distinct D timings if
            # possible, otherwise change the landing buffer. Prefer the safer gap.
            viable=[a for a,l in support.items() if {72,80,88}<={x['desired'] for x in l}]
            assert len(viable)>=2,(form,st,viable)
            early=min(viable)
            late=max((k for k in viable if k!=early),key=lambda k:(k[0],len(support[k]),-k[1]))
            both=set.intersection(*[{r['gap'] for r in support[k]} for k in (early,late)])
            best=[r for k in (early,late) for r in support[k]]
            # Never permit a jab gap with an observed failed head or throw at that gap.
            fails=[r['jab_gap'] for r in rows if r['stock']==st and (r['dt'],r['at']) in (early,late) and r['jab_f'] and not r['complete']]
            reach=max(r['jab_gap'] for r in best if r['jab_gap']<min(fails,default=200))
            valid=[g for g in both if max(r['jab_gap'] for r in best if r['gap']==g)<=reach]
            cfg[str(st)]=dict(early=early,late=late,reach=reach,gaps=sorted(valid),tested=len(hits))
        cfg['target']=80
    (B/'profiles.json').write_text(json.dumps(out,indent=1))
    print('forms',len(out),'late timing',collections.Counter(v['1']['late'] for v in out.values()),'reach',collections.Counter(v['1']['reach'] for v in out.values()))
if __name__=='__main__':profiles()


