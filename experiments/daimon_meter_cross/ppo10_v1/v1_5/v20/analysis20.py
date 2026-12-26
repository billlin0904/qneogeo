"""Pair on exact state and seed. One bootstrapped unit is all 102 fights for one lag."""
import numpy as np
import csv,json,sys
from collections import Counter,defaultdict
from scipy.stats import binomtest
from humanstats20 import read,save,nsum,count,B,R
from freeze20 import check,REF
def q(z):return int(z['outcome']=='W')-int(z['v19']=='W')
def score(a):
    return dict(n=len(a),v19=sum(x['v19']=='W' for x in a),v20=sum(x['outcome']=='W' for x in a),
        delta=sum(q(x) for x in a),gained=sum(q(x)>0 for x in a),lost=sum(q(x)<0 for x in a),
        different=count(a,'first'),picks=nsum(a,'picks'),obs=nsum(a,'observations'),
        **{k:nsum(a,k) for k in 'old_grab grab old_miss miss old_jab jab old_stuffed stuffed old_jab_damage_events jab_damage_events old_loss new_loss old_deal new_deal'.split()})
def main():
    check()
    games,picks,obs,execs,dec,send,held=[read(R/(k+'.csv')) for k in ('games','picks','observations','execution','decisions','sends','heldout')]
    assert len(games)==5100 and len(picks)==len(dec)==nsum(games,'picks') and nsum(games,'observations')==len(obs)
    assert len(execs)==len(send)
    for a,b in zip(execs,send):
        assert all(a[k]==b[k] for k in b if a['cmd']!='214D' or k not in ('entered','stock_loss'))
    for a,b in zip(dec,picks):
        assert all(a[k]==b[k] for k in ('id','frame','act','arm','multi','key','gap'))
    # The live preliminary audit used a 12-frame check for all motions. Reconcile 214D using
    # the longer 133→135 window from the independent reconstruction before publishing.
    save(R/'sends.csv',[{k:x[k] for k in send[0]} for x in execs])
    names={(z['ch'],z['ex']):z['name'] for z in read(REF/'results/ranking.csv')}
    def form(z):return games[int(z['id'])]['cpu'],games[int(z['id'])]['ex']
    def title(z):return names[form(z)]
    rank=[];rows=[]
    for (ch,ex),name in names.items():
        a=[z for z in games if form(z)==(ch,ex)]
        assert len(a)==100
        row=dict(name=name,ch=ch,ex=ex,**score(a))
        for i in range(2):
            small=score([x for x in a if int(x['side'])==i])
            assert small['n']==50
            row.update({f'p{i+1}_{k}':small[k] for k in ('v19','v20')})
        h=[r for r in held if r['ch']==ch and r['ex']==ex]
        assert len(h)>0 and len(set(r['side'] for r in h))==2
        row.update(holdout=len(h),multi_cases=sum(int(r['multi']) for r in h),multi_picks=sum(int(r['multi']) for r in dec if form(r)==(ch,ex)))
        for k in ('combined','nash','cover','ab','heavy','ab_throw'):
            row['held_'+k]=float(np.mean([float(r[k]) for r in h]))
        rank.append(row)
    rank.sort(key=lambda z:(-z['v20'],-z['v19'],int(z['ex']),int(z['ch'])))
    save(R/'ranking.csv',rank)
    clusters=[games[j:j+102] for j in range(0,5100,102)]
    assert all(len(set(x['lag'] for x in z))==1 for z in clusters)
    distributions=np.array([sum(q(x) for x in a) for a in clusters])
    rng=np.random.default_rng(20041)
    samples=rng.choice(distributions,size=(20000,50),replace=True).sum(1)/51
    lo,hi=map(float,np.quantile(samples,[.025,.975]))
    save(R/'by_opening.csv',[dict(lag=x[0]['lag'],seed=x[0]['seed'],**score(x)) for x in clusters])
    main=score(games)
    main['ci']=[lo,hi];main['p']=float(binomtest(main['gained'],main['gained']+main['lost']).pvalue) if main['gained']+main['lost'] else 1
    main['side']=[score([x for x in games if x['side']==side]) for side in '01']
    main['old']=dict(Counter(z['v19'] for z in games));main['new']=dict(Counter(z['outcome'] for z in games))
    assert main['old']==dict(W=4250,D=9,L=841)
    main['forms']=[sum((x['delta']>0)-(x['delta']<0)==i for x in rank) for i in [1,0,-1]]
    for k in 'frames old_frames old_clock clock_end skip brake delay censor adapted'.split():main[k]=nsum(games,k)
    main['draw_diff']=nsum(dec,'changed');main['dist_diff']=nsum(dec,'distribution_changed')
    main['ppo_diff']=sum(z['arm']!=z['before_ppo'] for z in dec)
    main['multis']=nsum(dec,'multi');main['multi_forms']=len(set(form(r) for r in dec if int(r['multi'])))
    main['obs_dist']=dict(Counter(z['col'] for z in obs))
    main['rows']=dict(Counter(z['arm'] for z in dec))
    main['exact']=sum(z['key'][0].isdigit() for z in dec)
    main['max_risk']=max(float(z['risk']) for z in dec)
    assert main['max_risk']<.040001
    main['forms_used']=len(set(form(r) for r in dec))
    main['sends']={}
    for c in ('6AB','214D','punish'):
        a=[z for z in execs if z['cmd']==c];fired=[z for z in a if int(z['entered'])]
        main['sends'][c]=dict(n=len(a),forms=len(set(form(r) for r in fired)),**{k:count(a,k) for k in 'entered miss contact damage stock_loss crossed'.split()},hurt=count(fired,'loss_same_act'))
    groups=defaultdict(list)
    for z in games:
        if z['first']=='0':k='same'
        elif z['a20']=='v20_continue':k='jab'
        elif z['a20']=='v20_brake':k='throw'
        elif z['a20'].startswith('v20_'):k='defense'
        else:k='other'
        groups[k].append(z)
    attr=[dict(first_group=k,**score(a)) for k,a in sorted(groups.items())]
    save(R/'first_input.csv',attr)
    main['first']=attr
    main['held']={}
    for label,select in [('all',held),('multi',[z for z in held if int(z['multi'])]),('mid',[z for z in held if z['level']=='mid'])]:
        main['held'][label]=dict(n=len(select),forms=len(set((z['ch'],z['ex']) for z in select)),exact=nsum(select,'exact'),**{k:float(np.mean([float(r[k]) for r in select])) for k in ('cover','ab','heavy','ab_throw','nash','combined')})
    (R/'overall.json').write_text(json.dumps(main,indent=2))
    print('main',main['v19'],main['v20'],main['delta'],main['ci'],main['p'],main['forms'])
    print('commands',main['sends'])
if __name__=='__main__':main()
