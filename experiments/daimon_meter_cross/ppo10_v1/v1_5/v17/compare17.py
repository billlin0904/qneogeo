"""Matched estimates. Outcomes never influence training or the choice of run IDs."""
from audit17 import B,FORMS
import csv,json
from collections import Counter
from scipy.stats import binomtest
import numpy as np

R=B/'results'
def read_file(name):
    with (R/name).open(encoding='utf-8-sig') as f:
        return [{k:(int(v) if v.isdigit() and k not in ('sha','trace') else v) for k,v in z.items()} for z in csv.DictReader(f)]
with (B.parent/'roster.csv').open(encoding='utf-8-sig') as inf:
    names=[z[1] for z in list(csv.reader(inf))[1:]]
def name(ch,ex):
    return ('Ω ' if ch==36 else '裏')*ex+names[ch]
def all_links(x):return x['all_tenchi']+x['all_hell']
def extra_links(x):return x['v17_tenchi']+x['v17_hell']
def winners(rs):return sum(x['outcome']=='W' for x in rs)
def cases(rows):
    a,b=zip(*rows)
    n=len(a)
    win=lambda z:z['outcome']=='W'
    up=sum(win(y) and not win(x) for x,y in rows)
    dn=sum(win(x) and not win(y) for x,y in rows)
    return dict(n=n,old=winners(a),new=winners(b),delta=(up-dn)*100/n,
                up=up,down=dn,old_links=sum(map(all_links,a)),new_links=sum(map(all_links,b)),
                triggers=sum(x['picks'] for x in b),observations=sum(x['observations'] for x in b),
                new_only_links=sum(map(extra_links,b)),p1=winners([x for x in b if not x['side']]),
                p2=winners([x for x in b if x['side']]))
def compare():
    a=read_file('games_base.csv');b=read_file('games_new.csv')
    links={arm:read_file(f'links_{arm}.csv') for arm in ('base','new')}
    assert len(a)==len(b)==5100
    for arm,rows in [('base',a),('new',b)]:
        assert len(links[arm])==sum(map(all_links,rows))
        assert not sum(x['link_rejected'] for x in rows)
        assert max(float(x['budget_peak']) for x in rows)<=.040001
        assert len({(x['cpu'],x['ex'],x['side'],x['lag']) for x in rows})==5100
    by={};pairs=list(zip(a,b))
    for i,(x,y) in enumerate(pairs):
        assert i==x['id']
        assert all(x[key]==y[key] for key in ('id','sha','seed','side','cpu','ex','lag'))
        by.setdefault((x['cpu'],x['ex']),[]).append((x,y))
    assert list(by)==FORMS
    form_table=[]
    for (ch,ex),d in by.items():
        assert len(d)==100 and sum(z[0]['side'] for z in d)==50
        form_table.append(dict(name=name(ch,ex),cpu=ch,ex=ex,**cases(d)))
    form_table.sort(key=lambda z:(-z['new'],-z['delta'],z['cpu'],z['ex']))
    with (R/'ranking.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(form_table[0]));w.writeheader();w.writerows(form_table)
    T=cases(pairs)
    diffs=np.array([int(y['outcome']=='W')-int(x['outcome']=='W') for x,y in pairs]).reshape(50,102).mean(axis=1)*100
    rng=np.random.default_rng(170098)
    T['ci']=np.quantile(diffs[rng.integers(0,50,(20000,50))].mean(1),[.025,.975]).tolist()
    T['p']=binomtest(T['up'],T['up']+T['down']).pvalue if T['up']+T['down'] else 1.
    T['affected']=sum(any(x[key]!=y[key] for key in ('outcome','frames','hp','opp')) for x,y in pairs)
    T['by_seat']=[cases([pair for pair in pairs if pair[0]['side']==s]) for s in (0,1)]
    T['reactions']=sum(x['observations'] for x in b)
    for z in ('budget','adapted','bayes_change','final_change','censored','early','late','guard','stand_d','probe','jump_action','link_request','stop','v17_hell','v17_tenchi'):
        T[z]=sum(x[z] for x in b)
    T['peak']=max(float(x['budget_peak']) for x in b)
    T['new_link_forms']=len(set((x['cpu'],x['ex']) for x in b if extra_links(x)))
    T['all_link_forms']=len(set((x['cpu'],x['ex']) for x in b if all_links(x)))
    T['forms_picked']=sum(x['triggers']>0 for x in form_table)
    T['forms_obs']=sum(x['observations']>0 for x in form_table)
    for arm,rows in [('base',a),('v17',b)]:
        T[arm]=dict(Counter(x['outcome'] for x in rows))
        for k in ['frames','timeout','all_hell','all_tenchi']:
            T[arm][k]=sum(x[k] for x in rows)
        T[arm]['left']=winners([x for x in rows if not x['side']])
        T[arm]['right']=winners([x for x in rows if x['side']])
    T['changes']=[sum(z['delta']*direction>0 for z in form_table) for direction in (1,-1)]
    (R/'comparison.json').write_text(json.dumps(T,indent=2))
    print(T)
    return T,form_table
if __name__=='__main__':compare()

