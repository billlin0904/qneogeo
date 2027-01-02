"""Estimate paired response games. Only the practice forks may use scripted P2.
Each context also gets an untouched Level 8 branch and the exact old trajectory.
"""
import argparse, csv, json, sys, subprocess as sp
from collections import Counter, defaultdict
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np

def counter(t,reply):
    if reply=='rush':
        return 128 if t<6 else 130 if t<10 else 96
    if reply=='strike':return 544 if t<6 else 96
    if reply=='air':return 144 if t<5 else 512 if 12<=t<16 else 96 if t>=18 else 0
    return 96

def collect(src,out,approach=False):
    import team
    from review_guard import inputs
    from response_game import Sensor,Move,actions,COLS,flip
    meta,games,rows=inputs(src)
    assert (src/'finish.json').exists()
    count=Counter()
    with team.Match(False) as m,out.open('x',encoding='utf8',newline='') as file:
        writer=csv.writer(file)
        writer.writerow('run round f who foe ctx act age gap spent move reply damage taken peak n'.split())
        metadata=csv.writer(extra:=out.with_suffix('.windows').open('x',encoding='utf8',newline=''))
        metadata.writerow('run round f who foe ctx act age gap spent'.split())
        m.side,m.me,m.them=0,0x8100,0x8300
        snap=m.dir/'branch.state'
        for _ in range(meta['intro']):m.step(0)
        for j,row in enumerate(rows[1:],1):
            n,f=row['round'],row['round_frame']
            if f==1:
                sensor=Sensor()
                pause=0
            if f:
                ctx=sensor.read(m)
                if ctx and approach and '/approach/' not in ctx:
                    metadata.writerow([src.name,n,f,row['who'],row['cpu'],ctx,sensor.prev,sensor.age,m.gap(),int(sensor.spent)])
                    ctx=None
                elif ctx and not approach and '/approach/' in ctx:
                    ctx=None
                if ctx and f>=pause and count[n,ctx]<5:
                    count[n,ctx]+=1
                    pause=f+48
                    w=row['who']
                    h,q,x,y,g,_,s=m.sample()[:7]
                    m.c.save(snap)
                    horizon=192 if w==15 else 88
                    header=[src.name,n,f,w,row['cpu'],ctx,y,sensor.age,g,int(sensor.spent)]
                    old=rows[min(j+horizon-1,games[n-1]['end'])]
                    writer.writerow(header+['base','native',q-old['opp_hp'],h-old['hp'],old['combo'],old['frame']-j+1])
                    for reply in (*COLS,'native'):
                        for name in actions(w,s):
                            m.c.load(snap)
                            if reply!='native':m.r[m.them+0x171]=1
                            opt=Move(m,name)
                            released=False
                            peak=0
                            for t in range(horizon):
                                k=opt.next(m) if not released else None
                                if k is None:
                                    released=True
                                    k=96 if m.face() else 160
                                p=counter(t,reply) if reply!='native' else 0
                                m.step(k,flip(p) if m.face() else p)
                                a,b,_,_,_,combo=m.sample()[:6]
                                peak=max(peak,combo)
                                if not min(a,b) or m.r[0xa83a]==m.r[0xa83b]==0:break
                            writer.writerow(header+[name,reply,q-b,h-a,peak,t+1])
                    m.c.load(snap)
                    file.flush()
            m.step(row['p1'])
            if f:
                assert m.sample()[:7]==tuple(row[k] for k in 'hp opp_hp my_act opp_act gap combo meter'.split()),(n,f)
        extra.close()
        print(src.name,'samples',sum(count.values()),'frames',len(rows)-1,flush=True)

def solve_all(folder):
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'chizuru/v03'))
    from solve import solve
    cells=defaultdict(lambda:defaultdict(dict))
    for path in sorted(folder.glob('d???.csv')):
        for z in csv.DictReader(path.open(encoding='utf8')):
            key=z['run'],z['round'],z['f']
            cells[z['ctx']][z['move'],z['reply']][key]=int(z['damage'])-int(z['taken'])
    out={}
    for k,data in sorted(cells.items()):
        ref=data['base','native']
        rows=list(dict.fromkeys(n for n,c in data if n!='base'))
        cols=['rush','strike','air','wait']
        def net(n,c):
            assert data[n,c].keys()==ref.keys()
            return np.array(list(data[n,c].values()))
        M=np.array([[.5+net(n,c).mean()/208 for c in cols] for n in rows])
        sol=solve(M)
        native=np.array([net(n,'native') for n in rows])
        diff=np.asarray(sol['p'])@native-net('base','native')
        lift=float(diff.mean())
        # No override without observed improvement against the actual CPU.
        enabled=len(ref)>=3 and lift>0 and sol['value']>=.5-1e-6
        out[k]=dict(actions=rows,columns=cols,M=M.tolist(),**sol,N=len(ref),native_mean=native.mean(1).tolist(),
                    lift=lift,enabled=enabled,base=float(net('base','native').mean()))
        print(k,len(ref),enabled,'gain',round(lift,2),{a:round(p,3) for a,p in zip(rows,sol['p']) if p>1e-5})
    with (folder/'matrix.json').open('x') as f:json.dump(dict(tables=out),f,indent=1)

def batch(src,dest,approach=False):
    dest.mkdir(parents=True)
    def child(d):
        with (dest/(d.name+'.log')).open('xb') as log:
            op='one-approach' if approach else 'one'
            sp.run([sys.executable,'-B','-u',__file__,op,str(d),str(dest/(d.name+'.csv'))],
                   stdout=log,stderr=sp.STDOUT,check=True,creationflags=getattr(sp,'CREATE_NO_WINDOW',0))
    with ThreadPoolExecutor(5) as pool:list(pool.map(child,sorted(src.glob('d???'))))
if __name__=='__main__':
    op, *args=sys.argv[1:]
    if op=='solve':
        solve_all(Path(*args))
    else:
        {'one':collect, 'batch':batch, 'one-approach':collect, 'approach':batch}[op](
            *map(Path,args), approach=op.endswith('approach'))
