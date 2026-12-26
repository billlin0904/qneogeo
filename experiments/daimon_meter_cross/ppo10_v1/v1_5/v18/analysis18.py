"""Summarize paired wins and local costs. No games or model selection here."""
from build18 import *
import numpy as np
import math
def rows(path):
    with path.open(encoding='utf-8-sig') as f:
        return [{k:(int(v) if k not in ('trace','sha') and v.lstrip('-').isdigit() else v) for k,v in x.items()} for x in csv.DictReader(f)]
def output(name,data):
    with (R/name).open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
def names():
    with (B.parent/'roster.csv').open(encoding='utf-8-sig') as f:raw=[r[1] for r in list(csv.reader(f))[1:]]
    return {(a,b):('Ω ' if a==36 else '裏')*b+raw[a] for a,b in FORMS}
def counts(games):
    old=sum(x['v17']=='W' for x in games);new=sum(x['outcome']=='W' for x in games)
    up=sum(x['v17']!='W' and x['outcome']=='W' for x in games)
    down=sum(x['v17']=='W' and x['outcome']!='W' for x in games)
    assert new-old==up-down
    touched=[x for x in games if x['first']]
    return dict(n=len(games),v17=old,v18=new,delta_pp=round(100*(new-old)/len(games),5) if games else 0,
        gained=up,lost=down,touched=len(touched),mid=sum(x['mid'] for x in games),
        low=sum(x['low'] for x in games),follow=sum(x['follow'] for x in games),
        less=sum(x['new_cost']<x['old_cost'] for x in touched),more=sum(x['new_cost']>x['old_cost'] for x in touched),
        cost17=sum(x['old_cost'] for x in touched),cost18=sum(x['new_cost'] for x in touched))
def summarize():
    g=rows(R/'games.csv');ev=rows(R/'interventions.csv')
    assert len(g)==5100 and [x['id'] for x in g]==list(range(5100))
    main=counts(g);assert main['v17']==4190
    assert main['low']+main['mid']==len(ev) and main['follow']==sum(x['stage']>1 for x in ev)
    diff=np.array([int(x['outcome']=='W')-int(x['v17']=='W') for x in g]).reshape(50,102)
    means=diff.mean(1)
    boot=np.random.default_rng(18041).choice(means,size=(20000,50),replace=True).mean(1)
    ci=(np.quantile(boot,[.025,.975])*100).tolist()
    n=main['gained']+main['lost']
    p=min(1,2*sum(math.comb(n,i) for i in range(min(main['gained'],main['lost'])+1))/(2**n))
    levels=rows(R/'levels.csv');forms=names()
    ranking=[]
    checks=[]
    for form in FORMS:
        ch,ex=form
        data=[z for z in g if (z['cpu'],z['ex'])==form]
        assert len(data)==100 and sum(z['side'] for z in data)==50
        lv=[z for z in levels if (z['ch'],z['ex'])==form and z['active']]
        trials=rows(R/f'check-{ch:02d}-{ex}.csv')
        assert len(trials)==32
        for a,b in zip(trials[::2],trials[1::2]):
            assert all(a[j]==b[j] for j in ('ch','ex','side','lag','gap','route','delay'))
            assert a['arm']=='stand' and b['arm']=='guard18'
            record={j:a[j] for j in ('ch','ex','side','lag','gap','route','delay')}
            checks.append(dict(**record,base=a['contacts'],new=b['contacts'],base_hits=a['hits'],new_hits=b['hits'],
                               new_blocks=b['blocks'],base_cost=a['damage'],new_cost=b['damage']))
        z=counts(data)
        rank=dict(name=forms[form],ch=ch,ex=ex,**z,
            p1=sum(x['outcome']=='W' and x['side']==0 for x in data),p2=sum(x['outcome']=='W' and x['side']==1 for x in data),
            upper_entries=sum(x['level']=='upper' for x in lv),mid_entries=sum(x['level']=='mid' for x in lv),
            low_entries=sum(x['level']=='low' for x in lv),multi_entries=sum(x['stage']>1 for x in lv))
        ranking.append(rank)
    ranking.sort(key=lambda x:(-x['v18'],-x['delta_pp'],x['ch'],x['ex']))
    output('ranking.csv',ranking);output('sequences.csv',checks)
    paired=[x for x in checks if x['base'].endswith('/H') and '/B ' in x['base']]
    assert all(x['new_blocks']==2 and not x['new_hits'] for x in paired)
    assert len({(z['ch'],z['ex']) for z in paired})==51
    axes=[]
    for typ in ('mid','low','second_or_more','no_change'):
        s=[z for z in g if (z['first_type']==typ or typ=='second_or_more' and z['first_stage']>1 or typ=='no_change' and not z['first'])]
        axes.append(dict(first=typ,**counts(s)))
    output('first_decision.csv',axes)
    freq=Counter((e['cpu'],e['ex'],e['act'],e['stage'],e['level']) for e in ev)
    output('actions.csv',[dict(name=forms[k[:2]],ch=k[0],ex=k[1],act=k[2],stage=k[3],level=k[4],n=n)
                          for k,n in freq.most_common()])
    stats=dict(main=main,ci=ci,p=p,split=[counts([x for x in g if x['side']==s]) for s in (0,1)],
        time=[sum(min(x['old_hp'],x['old_opp'])>0 for x in g),sum(x['clock_end'] for x in g)],
        outcomes=[dict(Counter(x[k] for x in g)) for k in ('v17','outcome')],
        frames=[sum(x[k] for x in g) for k in ('old_frames','frames')],
        improve=sum(x['delta_pp']>0 for x in ranking),regress=sum(x['delta_pp']<0 for x in ranking),
        seq=len(checks),paired=len(paired),leaks=sum(x['new_hits']>0 for x in checks),
        first=axes,active_forms=len({(e['cpu'],e['ex']) for e in ev}),
        omega=sum(e['cpu']==36 and e['ex']==1 and e['act']==159 and e['stage']==2 for e in ev))
    (R/'statistics.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf8')
    return stats,ranking
if __name__=='__main__':print(summarize()[0])
