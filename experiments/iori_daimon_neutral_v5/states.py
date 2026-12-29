"""Causal FBNeo samples. Excludes the incident replay and all new live starts."""
from pathlib import Path
import sys, csv, json, random, collections
ROOT=Path(__file__).resolve().parent
EXP=ROOT.parent
sys.path.insert(0,str(EXP/'iori_daimon_guard_v1'))
from lab import fb,lab,ref,life
from guard import READY
CALM=(0,1,2,21,22,23,26,27,29,30,31,35,36,37)
def collect():
    dest=ROOT/'fixtures'
    dest.mkdir()
    sources=['iori_daimon_corner_v4/show10','iori_daimon_corner_v2/show10',
             'iori_daimon_guard_v1/fresh10_live','iori_daimon_guard_v1/duel03']
    options=collections.defaultdict(list)
    for rel in sources:
        root=EXP/rel
        sched=ref.read(root/'results.json')
        last={}
        for t in ref.rows(root/'frames.csv'):
            game=int(t['round'])
            frame=int(t['frame'])
            g=int(t['gap'])
            da,ia=(int(t[k]) for k in ['daimon_act','iori_act'])
            if (frame<45 or not 96<=g<=205 or da not in CALM or ia not in CALM
                or min(int(t['iori_hp']),int(t['daimon_hp']))<13):continue
            band=0 if g<120 else 1 if g<=150 else 2
            if frame-last.get((game,band),-100)<80:continue
            last[game,band]=frame
            lag=sched[game-1]['lag']
            assert lag!=160
            options[band].append((rel,game,lag,frame))
    picked=collections.defaultdict(set)
    for band,a in options.items():
        random.Random(795+band).shuffle(a)
        a.sort(key=lambda x: x[3]<90)
        for rel,n,lag,f in a[:32]:
            picked[rel,n,lag].add(f)
    pts=[]
    with lab() as c:
        for (rel,n,lag),frames in picked.items():
            c.load(EXP/rel/f'{lag}.state')
            for z in ref.rows(EXP/rel/'frames.csv'):
                if int(z['round'])!=n:continue
                c.step(int(z['daimon_pad']),int(z['iori_pad']))
                f=int(z['frame'])
                if f not in frames:continue
                d,i=fb.fighters(c.ram())
                assert (d.x,i.x,d.animation,i.animation,life(d),life(i))==tuple(int(z[k]) for k in
                    'daimon_x iori_x daimon_act iori_act daimon_hp iori_hp'.split()),(rel,n,f)
                g=abs(d.x-i.x)
                if abs(d.y-i.y)<=3 and all(x.routine in READY and x.hitstop<=0 for x in [d,i]):
                    path=dest/f'{len(pts):03}.state'
                    c.save(path)
                    pts.append(dict(file=path.name,source=rel,game=n,lag=lag,frame=f,g=g,side=d.x<i.x,
                       band=int(g>=120)+int(g>150),sha256=ref.sha(path)))
                if f==max(frames):break
    print('eligible', {b:len(a) for b,a in options.items()},'ready',collections.Counter((z['band'],z['side']) for z in pts),flush=True)
    (dest/'index.json').write_text(json.dumps(pts,indent=2))
if __name__=='__main__':collect()
