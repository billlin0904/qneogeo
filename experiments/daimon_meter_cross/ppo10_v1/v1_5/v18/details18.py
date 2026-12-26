from analysis18 import *
import gzip

def exceptions(games):
    # Cases where the first switched guard path paid more HP. Inspect both
    # trajectories independently; do not infer a cause from the outcome alone.
    out=[];lookup=names()
    for z in games:
        if z['new_cost']<=z['old_cost']:continue
        for arm,root in [('v17',B.parent/'v17'/'runs'/'new'),('v18',B/'runs')]:
            file=root/f"{z['id']:04d}.csv.gz"
            with gzip.open(file,'rt') as f:data=list(csv.DictReader(f))
            j=z['first']-1;last=data[j-1];act=z['first_act']
            flip=0;hit=0;action='';before=int(last['hp'])
            for rec in data[j:j+45]:
                if not flip and (int(rec['px'])-int(rec['dx']))*(int(last['px'])-int(last['dx']))<0:flip=int(rec['frame'])
                if not hit and int(rec['hp'])<before:
                    hit=int(rec['frame']);action=rec['action']
                if int(rec['p'])!=act:break
            out.append(dict(id=z['id'],arm=arm,name=lookup[z['cpu'],z['ex']],act=act,stage=z['first_stage'],first=z['first'],
                            first_input=data[j]['pad'],side_change=flip,first_damage=hit,decision=action,
                            cost=z['old_cost' if arm=='v17' else 'new_cost'],outcome=z['v17' if arm=='v17' else 'outcome']))
    if out:output('exceptions.csv',out)
    return out

def sequence_table():
    # Publish the actual two-contact strings rather than a list of attempted routes.
    m=defaultdict(Counter)
    for z in rows(R/'sequences.csv'):
        base=z['base'].split()
        if len(base)!=2 or not (base[0].endswith('/B') and base[1].endswith('/H')):continue
        act1,act2=[int(r.split('/')[1]) for r in base]
        k=(z['ch'],z['ex'],act1,act2)
        m[k]['pairs']+=1;m[k]['blocked']+=z['new_blocks']==2
        m[k]['p2']+=z['side']
        m[k]['reproduced']+=int([int(r.split('/')[1]) for r in z['new'].split()]==[act1,act2])
    forms=names();assert {k[:2] for k in m}==set(FORMS)
    out=[dict(角色=forms[k[:2]],角色碼=k[0],變體=k[1],首招ACT=k[2],次招ACT=k[3],配對數=v['pairs'],兩招全擋=v['blocked'],
              新版兩招動作碼相同=v['reproduced'],大門P1=v['pairs']-v['p2'],大門P2=v['p2']) for k,v in sorted(m.items())]
    output('strings_zh.csv',out)
    return sum(v['reproduced'] for v in m.values())

def boss(games):
    data=[]
    for f in sorted(R.glob('omega-trace-*.csv')):data+=rows(f)
    verified={}
    for i in range(3):
        path=sorted((B/'logs').glob(f'omega-{i}-*.log'))[-1]
        for line in path.read_text(encoding='utf8',errors='ignore').splitlines():
            if line.startswith('verified '):
                _,n,a,l=line.split()
                verified[int(n),a]=int(l)
    for z in games:
        if (z['cpu'],z['ex'])==(36,1):
            for a,f in (('v17','old_frames'),('v18','frames')):assert verified[z['id'],a]==z[f]
    assert len(verified)==200
    output('omega_contacts.csv',sorted(data,key=lambda x:(x['id'],x['arm'],x['frame'])))
    vals=[]
    for arm in ('v17','v18'):
        subset=[e for e in data if e['arm']==arm]
        ok={(e['id'],e['start']) for e in subset if e['contact']==1 and e['result']=='block' and e['age']==7}
        second=[e for e in subset if (e['id'],e['start']) in ok and e['contact']==2 and e['age']==37]
        cnt=Counter(e['result'] for e in second)
        all37=Counter(e['result'] for e in subset if e['age']==37)
        vals.append(dict(arm=arm,first=len(ok),second=len(second),block=cnt['block'],hit=cnt['hit'],unknown=cnt['unknown'],
                         damage=sum(e['damage'] for e in second),high=sum(e['decision']=='guard18_high' for e in second),
                         all37_block=all37['block'],all37_hit=all37['hit'],all37_other=all37['unknown']))
    output('omega_stats.csv',vals)
    return vals
