"""Paired 3-way summary. Run in the system Python with SciPy, no gameplay changes."""
from humanstats21 import B,R,save,read,nsum,count
from freeze21 import V20,V19,check
from collections import Counter,defaultdict
import numpy as np
import json
from scipy.stats import binomtest

def tag(v):return v+'_' if v!='v21' else ''
def win(z,v):return int(z['outcome' if v=='v21' else v]=='W')
def d(z,v):return win(z,'v21')-win(z,v)
def changed(g,v):return int(g[v+'_first'])!=0
versions=('v19','v20','v21')

def compare(xs):
    counts=dict(n=len(xs))
    for v in versions:
        counts[v]=sum(win(z,v) for z in xs)
        if v=='v21':continue
        counts[v+'_delta']=sum(d(z,v) for z in xs)
        counts[v+'_gained']=sum(d(z,v)>0 for z in xs)
        counts[v+'_lost']=sum(d(z,v)<0 for z in xs)
        counts[v+'_changed']=sum(changed(z,v) for z in xs)
    return counts

def metrics(xs,v):
    t=tag(v)
    col=v if v!='v21' else 'outcome'
    score=Counter(z[col] for z in xs)
    o=dict(version=v,w=score['W'],l=score['L'],draw=score['D'],wr=100*score['W']/len(xs))
    for side in ('0','1'):
        o['p'+str(int(side)+1)]=sum(win(z,v) for z in xs if z['side']==side)
    for k in 'grab miss jab jab_damage_events stuffed clock_end frames'.split():
        o[k]=nsum(xs,t+k)
    o['miss_share']=100*o['miss']/(o['miss']+o['grab']) if o['miss']+o['grab'] else None
    return o

def main():
    check()
    games,pts,arb,dec,exe,obs=[read(R/(k+'.csv')) for k in ('games','first_points','arbitration','decisions','execution','observations')]
    assert len(games)==5100 and len(dec)==nsum(games,'picks') and len(exe)==nsum(games,'sends') and len(obs)==nsum(games,'observations')
    assert all(int(z['gap'])>=87 for z in arb if z['kind'] in ('skip','brake'))
    assert sum(changed(g,v) for g in games for v in versions[:2])==len(pts)
    rs=compare(games)
    m={v:metrics(games,v) for v in versions}
    assert [m[v]['w'] for v in versions[:2]]==[4250,4075]
    save(R/'summary.csv',list(m.values()))
    clusters=[games[i:i+102] for i in range(0,5100,102)]
    assert len(clusters)==50 and all(len(set(v['seed'] for v in a))==1 for a in clusters)
    by_open=[dict(seed=g[0]['seed'],lag=g[0]['lag'],**compare(g)) for g in clusters]
    save(R/'openings.csv',by_open)
    bootstrap=np.random.default_rng(21041).integers(0,50,(20000,50))
    diff={}
    for v in ('v19','v20'):
        changes=np.array([a[v+'_delta'] for a in by_open])
        lo,hi=map(float,np.quantile(changes[bootstrap].sum(1)/51,[.025,.975]))
        plus,minus=rs[v+'_gained'],rs[v+'_lost']
        assert int(changes.sum())==plus-minus
        diff[v]=dict(ref=v,gain=plus,lost=minus,n=plus-minus,pp=(plus-minus)/51,lo=lo,hi=hi,p=float(binomtest(plus,plus+minus).pvalue) if plus+minus else 1,
                     changed=rs[v+'_changed'])
    names={(r['ch'],r['ex']):r['name'] for r in read(V20/'results/ranking.csv')}
    def form(z):
        g=games[int(z['id'])]
        return g['cpu'],g['ex']
    ranks=[]
    for k,name in names.items():
        a=[z for z in games if form(z)==k]
        assert len(a)==100 and sum(z['side']=='1' for z in a)==50
        z=dict(name=name,ch=k[0],ex=k[1],**compare(a))
        for v in versions:
            for col,val in metrics(a,v).items():
                if col not in ('version','w','wr','miss_share'):z[v+'_'+col]=val
        for col in ('priority','brake','skip','picks','observations'):z[col]=nsum(a,col)
        ranks.append(z)
    ranks.sort(key=lambda x:(-x['v21'],-x['v19'],x['name']))
    assert len(ranks)==51
    save(R/'ranking.csv',ranks)
    for v in diff:
        diffs=[r[v+'_delta'] for r in ranks]
        diff[v].update(better=sum(x>0 for x in diffs),same=diffs.count(0),worse=sum(x<0 for x in diffs))
    save(R/'paired.csv',list(diff.values()))
    grouped=defaultdict(list)
    for z in pts:
        if z['baseline']!='v20':continue
        g=int(z['gap']);k=z['kind']
        grouped[k].append(z)
        if k in ('lift_brake','lift_skip'):
            grouped[k+('_near' if g<=65 else '_mid' if g<87 else '_far')].append(z)
    ledger=[]
    for k,a in sorted(grouped.items()):
        r=dict(group=k,n=len(a),delta=sum(d(games[int(z['id'])],'v20') for z in a))
        r.update({c:nsum(a,c) for c in ('old_grab','new_grab','old_miss','new_miss','old_loss','new_loss','old_dealt','new_dealt','old_jab','new_jab')})
        ledger.append(r)
    save(R/'first_impact.csv',ledger)
    # Separate changes by character and the very first different pad frame.
    # Later moves are allowed to diverge, so these are not independent treatment effects.
    groups=defaultdict(list)
    for p in pts:
        groups[(names[form(p)],p['baseline'],p['old_action'],p['new_action'],p['kind'])].append(p)
    movement=[]
    for (name,ver,old,new,kind),a in groups.items():
        q=[games[int(z['id'])] for z in a]
        gaps=[int(z['gap']) for z in a]
        movement.append(dict(name=name,ref=ver,old=old,new=new,kind=kind,n=len(q),
               plus=sum(d(z,ver)>0 for z in q),minus=sum(d(z,ver)<0 for z in q),
               delta=sum(d(z,ver) for z in q),min_gap=min(gaps),max_gap=max(gaps),
               old_grab=nsum(a,'old_grab'),new_grab=nsum(a,'new_grab'),
               old_miss=nsum(a,'old_miss'),new_miss=nsum(a,'new_miss')))
    assert sum(t['n'] for t in movement)==len(pts)
    save(R/'first_by_form.csv',sorted(movement,key=lambda z:(z['ref'],z['delta'],-z['n'])))
    owner=[z for z in arb if z['kind']=='priority']
    owners=Counter((names[form(z)],z['owner'],z['action']) for z in owner)
    save(R/'priority.csv',[dict(name=k[0],owner=k[1],action=k[2],n=n) for k,n in owners.most_common()])
    evidence=[]
    for v,dec1,e1,o1 in [('v20',read(V20/'results/decisions.csv'),read(V20/'results/execution.csv'),read(V20/'results/observations.csv')),('v21',dec,exe,obs)]:
        evidence.append(dict(version=v,picks=len(dec1),forms=len(set(form(z) for z in dec1)),multi=nsum(dec1,'multi'),
                      observed=len(o1),adapted=sum(float(z['lambda'])>0 for z in dec1),altered=nsum(dec1,'changed'),
                      post_ppo=sum(z['before_ppo']!=z['arm'] for z in dec1),risk=max(float(z['risk']) for z in dec1)))
        assert evidence[-1]['risk']<=.040001
        for cmd in ('6AB','214D','punish'):
            a=[z for z in e1 if z['cmd']==cmd];a1=[z for z in a if int(z['entered'])>0]
            row=evidence[-1];row[cmd]=len(a);row[cmd+'_fired']=len(a1)
            row[cmd+'_forms']=len(set(form(z) for z in a1))
            row[cmd+'_hurt_on_act']=count(a1,'loss_same_act')
            for col in ('damage','crossed','miss','contact','stock_loss'):
                row[cmd+'_'+col]=count(a,col)
        cover=[z for z in dec1 if z['arm']=='cover']
        row['multi_cover']=nsum(cover,'multi')
        row['cover']=len(cover)
        row['multi_forms']=len(set(form(z) for z in dec1 if int(z['multi'])))
    save(R/'defense.csv',evidence)
    distances=[int(z['gap']) for z in arb if z['kind']!='priority']
    extra=dict(priority=len(owner),priority_forms=len(set(form(z) for z in owner)),priority_games=count(games,'priority'),
               skip=nsum(games,'skip'),brake=nsum(games,'brake'),minimum=min(distances),under87=sum(x<87 for x in distances),
               at87=distances.count(87),rows=dict(Counter(z['arm'] for z in dec)),observed=dict(Counter(z['col'] for z in obs)))
    assert len(distances)==extra['brake']+extra['skip']
    hold=dict(metrics=m,difference=diff,evidence=evidence,extra=extra,seed=21041)
    (R/'overall.json').write_text(json.dumps(hold,indent=2))
    print([q['w'] for q in m.values()])
    print(diff)
    print(extra)
if __name__=='__main__':main()
