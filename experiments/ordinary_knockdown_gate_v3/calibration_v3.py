"""Verify actual contacts independently of the command chosen."""
from common import *
from collections import Counter
from itertools import combinations
from lock import verify

def contact(z,kind,act=None,t=None):
    return any(k==kind and (act is None or a==act) and (t is None or f==t)
               for f,k,a,_ in z['events'])
def safe(z):
    return all(contact(z,'taken_guard',t=f) for f,k,_,_ in z['events'] if k=='taken')
def dp(z):
    return any(contact(z,'taken_guard',a) for a in range(128,132)) and safe(z)

def mechanics(arm):
    rows=load(arm,'check')
    sub=ROOT/arm
    index={(x['hit_ram'],x['mode'],x['reply']):x for x in rows}
    details=[]
    for x in panel('check'):
        def sel(m,k):return index[x['hit_ram'],m,k]
        c=dict(family=x['family'],hit_ram=x['hit_ram'],seat=int(x['seat']),
               side='left' if int(x['hit_x'])<int(x['kyo_hit_x']) else 'right')
        if arm=='normal':
            for m in ('reference','low'):
                z=sel(m,'crouch')
                c[m]=z['first_act']==97 and contact(z,'dealt_guard',97,27)
            c['early_throw']=all(contact(sel('early_throw',k),'throw') for k in ('stand','crouch'))
            c.update(throw=contact(sel('throw','crouch'),'throw'),bait=dp(sel('bait','dp_c')))
            for m,a in (('hop_c',122),('hop_d',123)):
                z=sel(m,'jab')
                c[m+'_jab']=z['first_act']==a and contact(z,'dealt',a,27) and safe(z)
                for k in ('dp_a','dp_c'):c[m+'_'+k]=dp(sel(m,k))
                c[m]=all(c[m+'_'+k] for k in ('jab','dp_a','dp_c'))
            c['empty_low']=all(sel('empty_low',k)['executed'] and contact(sel('empty_low',k),ev,97,37)
                                 for k,ev in [('stand','dealt'),('crouch','dealt_guard')])
            z=sel('yuri','stand')
            c['yuri']=z['executed'] and (contact(z,'dealt',183) or contact(z,'dealt_guard',183))
            c['cross']=z['crossed']
            c['yuri_vs_jab']=contact(sel('yuri','jab'),'dealt',183)
            c['yuri_lost_to_jab']=not safe(sel('yuri','jab'))
        else:
            for m in options(arm):c[m]=sel(m,'crouch')['executed']
            c['tech_seen']=all(sel(m,k)['tech_seen'] for m in ('reference',)+options(arm)
                               for k in ('crouch','jab','back_roll','dp_c'))
        details.append(c)
    put(sub/'mechanics.csv',details)
    n=len(details)
    counts={k:sum(int(y[k]) for y in details) for k in list(details[0])[4:]}
    mirrors=Counter(str(y['seat'])+y['side'] for y in details)
    support={k:len({y['family'] for y in details if y[k]}) for k in options(arm)}
    checks=sum(z['heading_checks'] for z in rows)
    errors=sum(len(z['heading_errors']) for z in rows)
    criteria=dict(correct=all(counts[k]>=.95*n for k in options(arm)),mirrors=len(mirrors)==4,
        direction=checks>0 and not errors,support=min(support.values())>=3)
    if arm=='normal':criteria['low_preserved']=counts['reference']==counts['low']==n
    else:criteria['tech']=counts['tech_seen']==n
    out=dict(n=n,families=len({z['family'] for z in details}),counts=counts,mirrors=dict(mirrors),
             support=support,checks=checks,errors=errors,criteria=criteria,branches=len(rows))
    emit(sub/'mechanics.json',out)
    print(arm,out)
    return out

def first_gate(arm):
    sub=ROOT/arm
    out=read(sub/'mechanics.json')
    # Require a genuine best-action change. Ties at the column maximum are allowed.
    m=read(sub/'policy.json')['matrix']
    best=[{i for i in range(len(m)) if m[i][c]>=max(row[c] for row in m)-1e-9} for c in range(8)]
    out['column_leaders']={COLS[c]:[options(arm)[i] for i in sorted(ids)] for c,ids in enumerate(best)}
    out['criteria']['distinct_advantages']=any(a.isdisjoint(b) for a,b in combinations(best,2))
    out['passed']=all(out['criteria'].values())
    emit(sub/'mechanics_gate.json',out)
    return out

def chase(z):
    t=z['catch']
    events=z['events']
    after=[e for e in events if t is not None and e[0]>t]
    hits=[e[2] for e in after if e[1]=='dealt' and not contact(z,'dealt_guard',t=e[0])]
    start=hits[:1]==[98]
    rush=z['rush']
    extra=bool(rush and rush[0][2]<=47 and (len(hits)>1 or z['hp'][1]>0))
    combo=[98,179,142,146,150] if extra else [98,142,146,150]
    valid=(len(rush)==len(hits) and all(e[3]==i+1 or (i+1==len(hits) and z['hp'][1]==0 and not e[3]) for i,e in enumerate(rush)))
    full=valid and hits==combo
    early=valid and start and len(hits)<len(combo) and hits==combo[:len(hits)] and z['hp'][1]==0
    return dict(family=z['family'],hit_ram=z['hit_ram'],seat=z['seat'],mode=z['mode'],reply=z['reply'],
                observed=z['observed'],roll=z['roll'],catch=t,direct=z['direct'],near=start,full=full,rush=rush,forward_a=extra,
                early=early,interrupted=start and not (full or early),far_block=any(e[1:3]==['dealt_guard',99] for e in after),
                near_block=any(e[1:3]==['dealt_guard',98] for e in after),dealt=z['dealt'],taken=z['taken'],events=events)

def local(arm,kind):
    sub=ROOT/arm
    rows=load(arm,kind)
    roll=[chase(z) for z in rows if z['mode']!='reference' and (z['reply']=='back_roll' or z['observed']=='back_roll')]
    put(sub/(kind+'_roll_events.csv'),roll)
    metrics=[]
    for k in ['assigned','observed','direct']:
        seq=[z for z in roll if (z['reply']=='back_roll' if k=='assigned' else z['observed']=='back_roll' if k=='observed' else z['direct'])]
        for m in options(arm)+('TOTAL',):
            group=[z for z in seq if z['mode']==m or m=='TOTAL']
            metrics.append(dict(subset=k,mode=m,n=len(group),sent=sum(z['catch'] is not None for z in group),
                **{key:sum(z[key] for z in group) for key in ('direct','near','full','early','interrupted','far_block','near_block')}))
    put(sub/(kind+'_roll_summary.csv'),metrics)
    print(kind,arm,[z for z in metrics if z['mode']=='TOTAL' and z['subset']=='observed'])
    local_rows=[]
    for m in ('reference',)+options(arm):
        for k in COLS:
            group=[z for z in rows if z['mode']==m and z['reply']==k]
            if not group:continue
            local_rows.append(dict(mode=m,reply=k,n=len(group),correct=sum(z['observed']==k for z in group),
                other=sum(z['observed']=='other' for z in group),hp_for=sum(z['dealt'] for z in group),
                hp_against=sum(z['taken'] for z in group),hit=sum(contact(z,'dealt') for z in group),
                guard=sum(contact(z,'dealt_guard') for z in group),punished=sum(not safe(z) for z in group),
                yuri_hit=sum(contact(z,'dealt',183) for z in group),yuri_block=sum(contact(z,'dealt_guard',183) for z in group),
                error=sum(len(z['heading_errors']) for z in group)))
    put(sub/(kind+'_local.csv'),local_rows)
if __name__=='__main__':
    verify()
    for arm in ['normal','ab']:
        mechanics(arm)
        for k in ('check','dev'): local(arm,k)
        if (ROOT/arm/'policy.json').exists():first_gate(arm)
        if (ROOT/arm/'blind_matrix.csv').exists():local(arm,'blind')
