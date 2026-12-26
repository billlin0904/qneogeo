from validation19 import B,R,rows,names,write,Counter
from audit19 import verify
import numpy as np
from math import comb
import json

def paired(g):
    a=sum(z['v18']=='W' for z in g)
    b=sum(z['outcome']=='W' for z in g)
    win=sum(z['v18']!='W' and z['outcome']=='W' for z in g)
    loss=sum(z['v18']=='W' and z['outcome']!='W' for z in g)
    assert win-loss==b-a
    return dict(n=len(g),v18=a,v19=b,delta=b-a,gained=win,lost=loss,touched=sum(z['first']>0 for z in g),
       events=sum(z['changes'] for z in g),p1=sum(z['outcome']=='W' and z['side']==0 for z in g),p2=sum(z['outcome']=='W' and z['side']==1 for z in g))

def stats():
    verify()
    games=rows(R/'games.csv');events=rows(R/'interventions.csv')
    impact=rows(R/'first_impact.csv');tim=rows(R/'timing_by_character.csv')
    assert [z['id'] for z in games]==list(range(5100))
    assert [z['id'] for z in impact]==[z['id'] for z in games if z['first']]
    assert len(events)==sum(z['changes'] for z in games)
    assert all(len(z['state_sha'])==64 and z['first']==games[z['id']]['first'] for z in impact)
    for z in impact:
        g=games[z['id']]
        z.update(name=names()[z['cpu'],z['ex']],win18=g['v18'],win19=g['outcome'])
    write('contacts.csv',impact)
    c=paired(games);n=c['gained']+c['lost']
    p=min(1.,2*sum(comb(n,k) for k in range(min(c['gained'],c['lost'])+1))/2**n)
    values=np.array([int(z['outcome']=='W')-int(z['v18']=='W') for z in games]).reshape(50,102).mean(axis=1)*100
    ci=np.quantile(np.random.default_rng(19041).choice(values,(20000,50)).mean(1),[.025,.975])
    rank=[]
    for j,((ch,ex),name) in enumerate(names().items()):
        sub=[z for z in games if z['cpu']==ch and z['ex']==ex]
        t=tim[j];assert name==t['name'] and len(sub)==100 and sum(z['side'] for z in sub)==50
        rank.append(dict(name=name,ch=ch,ex=ex,**paired(sub),probe_hurt18=t['hurt18'],probe_hurt19=t['hurt19']))
    rank.sort(key=lambda z:(-z['v19'],z['name']))
    write('ranking.csv',rank)
    write('flips.csv',[dict(name=names()[z['cpu'],z['ex']],**z) for z in games if z['outcome']!=z['v18']])
    info=dict(p=p,ci=ci.tolist(),main=c,old=Counter(z['v18'] for z in games),new=Counter(z['outcome'] for z in games),
              frames=[sum(z[k] for z in games) for k in ('old_frames','frames')],
              time=[sum(min(z['old_hp'],z['old_opp'])>0 for z in games),sum(z['clock_end'] for z in games)],
              sides=[paired([z for z in games if z['side']==i]) for i in (0,1)],
              up=sum(z['delta']>0 for z in rank),down=sum(z['delta']<0 for z in rank),
              impact=Counter(z['v18_result']+'_'+z['v19_result'] for z in impact),
              losses=[sum(z[k] for z in impact) for k in ('v18_loss','v19_loss')],
              no_touch=paired([games[z['id']] for z in impact if z['v18_result']==z['v19_result']=='none']),
              rescued=paired([games[z['id']] for z in impact if z['v18_result']=='hurt' and z['v19_result']=='block']))
    (R/'overall.json').write_text(json.dumps(info,indent=2))
    return info,rank
if __name__=='__main__':print(stats()[0])
