"""Validate locked inputs via FBNeo and re-evaluate both sides' posterior draws."""
from states import ROOT,lab,ref,fb,life
from actions import D,I
from space_game import adapt,TABLES
import itertools as it,random,collections,csv,json,sys,time,subprocess as sp
from pathlib import Path
INC=ROOT.parent/'iori_daimon_corner_v4/one-20261227-211132-246219'
SHOW=ROOT/'show10'
def write(p,data):
    with p.open('x',encoding='utf8') as out:json.dump(data,out,ensure_ascii=False,indent=1)
def events(path):
    return [json.loads(l) for l in path.read_text('utf8').splitlines()]
def load(path):
    x=[]
    with path.open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):
            if r.get('events') is None:continue
            x.append({k:int(v) if v and v.lstrip('-').isdigit() else v for k,v in r.items()})
    return x

def longest(rr,mid=True):
    def k(r):
        if mid and r['gap']<96:return r['frame']
        return (r['daimon_x'],r['iori_x'],r['daimon_hp'],r['iori_hp'])
    return max((len(list(g)),r['frame']) for _,a in it.groupby(rr,k) if (g:=list(a)) and (r:=g[0]))
def same_gap(rr):
    def k(z):
        return (z['gap'],z['daimon_hp'],z['iori_hp']) if z['gap']>=96 else z['frame']
    return max(len(list(g)) for _,g in it.groupby(rr,k))

def inspect(events,side,seed,rr):
    counts={k:0. for k in (I if side=='d' else D)}
    rng=random.Random(seed+512693)
    result=collections.Counter()
    picks=[]
    for x in events:
        t=x['frame']
        if x['event']=='filter':
            assert side=='i' and x['gap']>=96
            result['filtered']+=1
            continue
        if x['event']=='observe':
            assert x['origin']<t
            if x['label']!='censored':
                counts={k:.85*w+int(k==x['label']) for k,w in counts.items()}
                result['updates']+=1
            else:result['censored']+=1
            assert counts==x['counts']
            continue
        assert x['event']=='choose' and x['counts']==counts
        game=TABLES[x['ctx']]
        meta=adapt(game,side,counts)
        assert all(meta[k]==x[k] for k in meta)
        u=rng.random()
        def draw(pi):
            j=0
            while j+1<len(pi) and sum(pi[:j+1])<=u*sum(pi):j+=1
            return game[side][j]
        sel=draw(meta['pi'])
        assert sel==x['selected']
        assert rr[t-1]['daimon_action' if side=='d' else 'rule']=='gap_'+sel
        result['choices']+=1
        result['shift']+=int(x['changed'])
        result['resample']+=int(sel!=draw(meta['prior']))
        result['urgent']+=int('hurry' in x['ctx'])
        result[sel]+=1
        acts=[v['daimon_act' if side=='d' else 'iori_act'] for v in rr[t-1:t+48]]
        expected={'roll':(51,),'stepD':(107,108),'hopD':(123,),'dash':(45,46),'checkC':(98,99),
                 'stepB':(97,),'hopC':(122,),'waveC':(154,)}
        actual=next((j for j,v in enumerate(acts) if v in expected.get(sel,())),None)
        if actual is not None:result['act_'+sel]+=1
        picks.append(dict(frame=t,role=side,selected=sel,prior_draw=draw(meta['prior']),context=x['ctx'],weight=x['weight'],
                          act_frame=t+actual if actual is not None else None))
    return dict(result),picks
def check(c,folder,n,item,res):
    state=(folder if folder==SHOW else INC)/f"{item['lag']}.state"
    assert item['state']==ref.sha(state)
    c.load(state)
    rr=[z for z in load(folder/'frames.csv') if z['round']==n]
    assert len(rr)==res['frames'] and rr[-1]['iori_hp']==res['iori'] and rr[-1]['daimon_hp']==res['daimon']
    for j,z in enumerate(rr,1):
        assert z['frame']==j
        c.step(z['daimon_pad'],z['iori_pad'])
        r=c.ram()
        d,i=fb.fighters(r)
        assert (life(d),life(i),d.x,i.x,d.animation,i.animation,r[0x82e2],r[0x84e2],r[0xa83b])==tuple(
            z[k] for k in 'daimon_hp iori_hp daimon_x iori_x daimon_act iori_act daimon_meter iori_meter time_bcd'.split()),(folder,n,j)
    assert min(life(d),life(i))==0 or r[0xa83a]==r[0xa83b]==0
    path=folder/f'r{n:02}'
    a,p=inspect(events(path/'daimon.jsonl'),'d',item['daimon_seed'],rr)
    b,q=inspect(events(path/'iori.jsonl'),'i',item['iori_seed'],rr)
    last=max((z['frame'] for z in rr if z['dealt'] or z['taken']),default=0)
    return dict(n=n,frames=len(rr),hp=[life(d),life(i)],ko=min(life(d),life(i))==0,still=longest(rr),
        same_gap=same_gap(rr),tail=len(rr)-last,daimon=a,iori=b,picks=p+q)
def audit(path,expected):
    out=ROOT/'audit'
    out.mkdir(exist_ok=True)
    plan=ref.read(path/'schedule.json')
    assert len(plan)==expected and len(set(z['state'] for z in plan))==expected
    for f,h in ref.read(path/'source.json').items():
        if (ROOT/f).is_file():assert ref.sha(ROOT/f)==h
    with lab() as c:
        for n,item in enumerate(plan,1):
            target=out/f'{path.name}-{n:02}.json'
            if target.exists():continue
            wait=time.monotonic()+150
            while not (path/'results.json').exists() or len(ref.read(path/'results.json'))<n:
                if time.monotonic()>wait:raise TimeoutError(n)
                time.sleep(3)
            z=check(c,path,n,item,ref.read(path/'results.json')[n-1])
            write(target,z)
            print(path.name,n,z['hp'],z['still'],len(z['picks']),flush=True)
def media():
    movie=SHOW/'Daimon-vs-Iori-Guard.mp4'
    m=ref.read(SHOW/'recording.json')
    results=ref.read(SHOW/'results.json')
    assert len(results)==10
    v,a=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(movie)]))['streams']
    assert int(v['nb_frames'])==m['frames']==results[-1]['video_ko']+180==sum(z['frames'] for z in results)+9*96+180
    assert v['width']==1326 and a['channels']==2 and abs(float(v['duration'])-float(a['duration']))<.12
    s=sp.run(['ffmpeg','-nostdin','-hide_banner','-xerror','-i',str(movie),'-af','volumedetect','-f','null','-'],stderr=sp.PIPE,check=True)
    volume=[l.split('volume: ')[-1] for l in s.stderr.decode(errors='replace').splitlines() if 'volume: ' in l][-2:]
    assert len(volume)==2 and float(volume[-1].split()[0])>-60
    pts=sp.check_output(['ffprobe','-v','error','-select_streams','v','-show_entries','packet=pts_time','-of','csv=p=0',str(movie)])
    times=sorted(float(z) for z in pts.splitlines() if z.strip())
    assert len(times)==m['frames']
    out=dict(sha=ref.sha(movie),trace=ref.sha(SHOW/'frames.csv'),duration=float(v['duration']),frames=m['frames'],
             duration_audio=float(a['duration']),audio=a['codec_name'],channels=a['channels'],levels=volume,
             starts=[times[z['video_first']-1] for z in results])
    write(ROOT/'audit/media.json',out)
    print(out)
if __name__=='__main__':
    if sys.argv[1]=='media':media()
    elif sys.argv[1]=='regression':
        for p in ['fork01','onlyD01','onlyI01','full01']:audit(ROOT/p,1)
    else:audit(SHOW,10)
