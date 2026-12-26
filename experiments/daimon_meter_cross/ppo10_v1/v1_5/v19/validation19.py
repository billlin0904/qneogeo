"""Build validation tables. No training and no updates to either release."""
from pathlib import Path
import csv,json,itertools,statistics
from collections import Counter,defaultdict
from analysis18 import rows,names
from cue19 import NAMES
B=Path(__file__).resolve().parent
R=B/'results'
def write(filename,data):
    with (R/filename).open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]))
        w.writeheader();w.writerows(data)
def table(kind):
    for (ch,ex),name in names().items():
        file=f'{kind}-{ch:02d}-{ex}.csv'
        yield name,rows(R/file),file
def sequence():
    data=[]
    for name,b,file in table('seq'):
        a=rows(B.parent/'v18'/'results'/file.replace('seq-','check-'))
        assert a[1::2]==b[::2] and len(b)==32
        for stand,old,new in zip(a[::2],b[::2],b[1::2]):
            t={k:old[k] for k in ('ch','ex','side','lag','gap','route','delay')}
            assert all(t[k]==new[k] for k in t)
            data.append(dict(name=name,**t,stand=stand['contacts'],v18=old['contacts'],v19=new['contacts'],
                hurt18=old['hits'],hurt19=new['hits'],block18=old['blocks'],block19=new['blocks'],loss18=old['damage'],loss19=new['damage']))
    assert len(data)==816
    write('sequences.csv',data)
    sub=[z for z in data if len(z['stand'].split())>1 and z['stand'].split()[0].endswith('/B') and z['stand'].split()[1].endswith('/H')]
    return dict(n=len(data),hurt18=sum(z['hurt18'] for z in data),hurt19=sum(z['hurt19'] for z in data),n_chain=len(sub),
                kept=sum(z['block19']>=2 and not z['hurt19'] for z in sub))
def group(r):
    def med(v):return statistics.median(v) if v else ''
    active=[z for z in r if z['switch']]
    crossed=[z for z in r if z['cross18']]
    useful=[z for z in active if z['result18']=='hurt' and z['result19']=='block']
    cnt=Counter((z['result18'][0]+z['result19'][0]) for z in r)
    return dict(n=len(r),triggered=sum(z['tick']>0 for z in r),changed=len(active),crossed=len(crossed),
        cross_hurt18=sum(z['result18']=='hurt' for z in crossed),cross_hurt19=sum(z['result19']=='hurt' for z in crossed),
        cross_save=sum(z['result19']=='block' and z['result18']=='hurt' for z in crossed),
        hurt18=sum(z['result18']=='hurt' for z in r),hurt19=sum(z['result19']=='hurt' for z in r),
        block18=sum(z['result18']=='block' for z in r),block19=sum(z['result19']=='block' for z in r),
        save=cnt['hb'],evade=cnt['hn'],regress=cnt['bh'],new_hit=cnt['nh'],kept=cnt['bb'],bypass=cnt['bn'],
        none_block=cnt['nb'],none_none=cnt['nn'],remain=cnt['hh'],
        loss18=sum(z['loss18'] for z in r),loss19=sum(z['loss19'] for z in r),
        median_lead_to_cross=med([z['cross18']-z['switch'] for z in active if z['cross18']]),
        median_save_lead_to_hit=med([z['frame18']-z['switch'] for z in useful]))
def stack(kind='stack'):
    prefix='' if kind=='stack' else kind+'_'
    data=[];forms=[]
    for name,r,file in table(kind):
        assert len(r)==432
        start=len(data)
        for a,b in zip(r[::2],r[1::2]):
            common={k:a[k] for k in 'ch ex side lag desired actual jump key press'.split()}
            assert all(b[k]==v for k,v in common.items()) and (a['version'],b['version'])==(18,19)
            data.append(dict(name=name,**common,tick=b['tick'],act=b['act'],opt=b['opt'],switch=b['switch'],
                        cross18=a['cross'],cross19=b['cross'],result18=a['result'],result19=b['result'],
                        frame18=a['frame'],frame19=b['frame'],loss18=a['cost'],loss19=b['cost']))
        forms.append(dict(name=name,ch=a['ch'],ex=a['ex'],**group(data[start:])))
    write(prefix+'jump_pairs.csv',data);write(prefix+'timing_by_character.csv',forms)
    for selection,key in [('side','side'),('jump','jump'),('button','key')]:
        write(prefix+'by_'+selection+'.csv',[{key:v,**group([z for z in data if z[key]==v])} for v in sorted(set(z[key] for z in data))])
    totals=group(data)
    totals['forms_saved']=sum(z['save']>0 for z in forms)
    totals['forms_crossed']=sum(z['crossed']>0 for z in forms)
    totals['forms_triggered']=sum(z['triggered']>0 for z in forms)
    totals['side_forms_crossed']=len({(z['name'],z['side']) for z in data if z['cross18']})
    totals['lead_hist']=dict(sorted(Counter(z['cross18']-z['switch'] for z in data if z['cross18'] and z['switch']).items()))
    return totals
def forks(kind):
    for name,r,file in table(kind):
        it=iter(r)
        for z in it:
            assert z['opt']==0
            a=[z]
            if z['tick']:a.extend(next(it) for i in range(5 if kind=='timings' else 1))
            yield name,a
def timing():
    by=defaultdict(Counter);residual=[];cases=0
    for (n1,a),(n2,b) in zip(forks('holdout'),forks('timings')):
        cases+=1;assert n1==n2 and a[0]==b[0]
        if not a[0]['tick']:continue
        assert len(b)==6 and [z['opt'] for z in b]==list(range(6))
        i=max(0,a[1]['opt'])
        assert all(a[1][k]==b[i][k] for k in ('result','frame','cost','switch','cross'))
        for key,z in zip((*NAMES,'ppo'),b+[a[1]]):
            by[key][z['result']]+=1
            by[key]['changed']+=int(z['switch']!=0)
            by[key]['cost']+=z['cost']
            by[key]['saved']+=int(z['result']=='block' and a[0]['result']=='hurt')
            by[key]['lost']+=int(z['result']=='hurt' and a[0]['result']=='block')
        if a[1]['result']=='hurt':
            residual.append(dict(name=n1,**a[1],block_options=' '.join(NAMES[j] for j,z in enumerate(b) if z['result']=='block')))
    assert cases==11016
    data=[dict(policy=key,**{k:c[k] for k in 'block hurt none changed saved lost cost'.split()}) for key,c in by.items()]
    write('timing_options.csv',data)
    if residual:write('residual.csv',residual)
    return dict(n=cases,miss=len(residual),recoverable=sum(bool(z['block_options']) for z in residual))
if __name__=='__main__':
    import sys
    if len(sys.argv)>1:
        print(sequence())
    else:
        d=dict(chain=sequence(),jump=stack(),timing=timing(),mirror=stack('mirror'))
        print(d)
        (R/'validation.json').write_text(json.dumps(d,indent=2))
