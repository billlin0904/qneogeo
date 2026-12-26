"""Empirical level table. Only paired observations with a real contact on BOTH sides."""
from pathlib import Path
from collections import Counter,defaultdict
import csv,json,hashlib
B=Path(__file__).resolve().parent
R=B/'results'
FORMS=[(i,0) for i in range(38)]+[(i,1) for i in (0,3,4,5,6,7,8,16,21,22,23,26,36)]
LABEL={('block','block'):'upper',('block','hurt'):'mid',('hurt','block'):'low'}
def samples():
    for ch,ex in FORMS:
        for source in ('scan','extra','timing'):
            path=R/f'{source}-{ch:02d}-{ex}.csv'
            with path.open() as f:
                for row in csv.DictReader(f):
                    assert int(row['ch'])==ch and int(row['ex'])==ex and 100<=int(row['lag'])<150
                    yield row
def key(z):return tuple(int(z[k]) for k in ('ch','ex','act','stage'))
def label(z):return LABEL.get((z['stand'],z['crouch']),'unknown')
def aggregate(rows):
    records=defaultdict(list)
    for z in rows:records[key(z)].append(z)
    tab={}
    for k,group in sorted(records.items()):
        freq=Counter(label(z) for z in group)
        good=[z for z in group if label(z)!='unknown']
        types={label(z) for z in good}
        typ='unknown' if not types else next(iter(types)) if len(types)==1 else 'conflict'
        gaps=[int(z['gap_now']) for z in good]
        times=[int(z[j]) for z in good for j in ('stand_at','crouch_at')]
        confidence=len(good)>=2 and len(types)==1
        tab[k]=dict(level=typ,active=int(confidence),n=len(good),upper=freq['upper'],mid=freq['mid'],low=freq['low'],
                    unknown=freq['unknown'],p1=sum(z['side']=='0' for z in good),p2=sum(z['side']=='1' for z in good),
                    cpu=sum(z['source'].startswith('CPU') for z in good),minGap=min(gaps,default=0),maxGap=max(gaps,default=0),
                    first=min(times,default=0),last=max(times,default=0))
    return tab
def build():
    rows=list(samples())
    with (B.parent/'roster.csv').open(encoding='utf-8-sig') as f:names=[r[1] for r in list(csv.reader(f))[1:]]
    tab=aggregate(rows)
    with (R/'levels.csv').open('w',encoding='utf-8-sig',newline='') as out:
        w=csv.writer(out);w.writerow(['name','ch','ex','act','stage',*next(iter(tab.values()))])
        for k,v in tab.items():w.writerow([('Ω ' if k[0]==36 else '裏')*k[1]+names[k[0]],*k,*v.values()])
    bank={','.join(map(str,k)):v for k,v in tab.items() if v['active']}
    assert {k[:2] for k,v in tab.items() if v['active']}==set(FORMS)
    for ch,ex in FORMS:
        assert {'upper','mid','low'} <= {v['level'] for k,v in tab.items() if k[:2]==(ch,ex) and v['active']},(ch,ex)
    for act,i,y in ((159,2,'mid'),(115,1,'low')):
        assert bank[f'36,1,{act},{i}']['level']==y
    (B/'defense18.json').write_text(json.dumps(bank,sort_keys=True,separators=(',',':')))
    print(len(rows),Counter(map(label,rows)),len(tab),Counter(v['level'] for v in tab.values()),'active',len(bank),Counter(v['level'] for v in bank.values()))
    print('omega',[tab.get((36,1,159,i)) for i in (1,2)])
if __name__=='__main__':build()
