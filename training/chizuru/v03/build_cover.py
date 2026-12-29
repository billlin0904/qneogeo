"""Controlled two-pad trials after real blocked contacts. Run with system Python."""
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import csv, json, sys, subprocess, hashlib
import numpy as np
from cover import Cover,contact,zone,ROWS,COLS,DURATION
from moves import orient,mask,flip,link,old
from lab import Match,ROOT,digest,word

CPUS=(0,2,5,9,15,27)
CONTROL='retry_c'


def opponent(m, key):
    return flip(key) if m.face() else key


def reply(name,t,cpu):
    if name=='special':
        if cpu==9:
            return 32 if t<40 else 18 if t<46 else 96
        motion=old.motion('41236A' if cpu==5 else '623A')
        return motion[t] if t<len(motion) else 96
    if name=='wait':
        return 96
    if name=='air':
        return 144 if t<6 else 2 if 14<=t<19 else 96
    if name=='rush':
        return 128 if t<2 or 4<=t<16 else 0 if t<4 else 130 if t<21 else 96
    if name=='low':
        return 128 if t<5 else 32 if t<7 else 544 if t<13 else 96
    return 2 if t<6 else 96


def collect(folder,cpu):
    with Match() as m,(folder/f'grid-{cpu}.csv').open('x',newline='') as out:
        w=csv.writer(out)
        w.writerow('state enemy side wall back distance act context action response observed damage taken net'.split())
        for side in (0,1):
            for wall in (0,1):
                for back in (0,10,19):
                    link.fixture(m,cpu,side,wall,back)
                    opening=m.dir/'start.state'
                    m.c.save(opening)
                    for pad in ([32,32]+[34]*5,old.BASIC['poke'],old.BASIC['reflect']):
                        m.c.load(opening)
                        for t in range(45):
                            m.step(orient(m,pad[t] if t<len(pad) else 0),opponent(m,96))
                            if contact(m):
                                break
                        else:
                            continue
                        h0,b0,x,_,distance,*_=m.sample()
                        ctx=zone(distance)
                        state=hashlib.sha256(bytes(m.r)).hexdigest()
                        pt=m.dir/'pivot.state'
                        m.c.save(pt)
                        for col in COLS:
                            for name in ROWS+(CONTROL,):
                                m.c.load(pt)
                                assert hashlib.sha256(bytes(m.r)).hexdigest()==state
                                opt=Cover(name)
                                released=False
                                first=None
                                for t in range(DURATION):
                                    y=word(m.r,m.them+114)
                                    if first is None and y in (0,1,2,21,22,23,24) and not 0<m.r[m.them+0x125]<128:
                                        first=t
                                    enemy=reply(col,t-first,cpu) if first is not None else 0
                                    key=None if released else opt.next(m)
                                    if key is None:
                                        released=True
                                        key=orient(m,96)
                                    m.step(key,opponent(m,enemy))
                                    opt.read(m)
                                h,p,*_=m.sample()
                                w.writerow([state,cpu,side,wall,back,distance,x,ctx,name,col,opt.response or 'unknown',
                                            b0-p,h0-h,b0-p-h0+h])
                        out.flush()


def solve_games(folder):
    from solve import solve
    groups=defaultdict(list)
    coverage=defaultdict(set)
    seen=set()
    actual=Counter()
    for cpu in CPUS:
        with (folder/f'grid-{cpu}.csv').open() as f:
            for r in csv.DictReader(f):
                key=(r['context'],r['action'],r['response'])
                assert (*key,r['state']) not in seen
                seen.add((*key,r['state']))
                groups[key].append(int(r['net']))
                coverage[key].add(r['state'])
                actual[r['response'],r['observed']]+=1
    games={}
    with (folder/'matrix.csv').open('x',newline='') as f:
        w=csv.writer(f)
        w.writerow('context action response states mean_net payoff eligible'.split())
        for ctx in ('recover-close','recover-space'):
            baseline=coverage[ctx,ROWS[0],COLS[0]]
            assert baseline
            M=[]
            for a in ROWS+(CONTROL,):
                line=[]
                for b in COLS:
                    k=ctx,a,b
                    assert coverage[k]==baseline
                    mean=float(np.mean(groups[k]))
                    score=.5+mean/208.
                    line.append(score)
                    w.writerow([ctx,a,b,len(baseline),mean,score,int(a!=CONTROL)])
                if a!=CONTROL:
                    M.append(line)
            sol=solve(np.array(M))
            games[ctx]=dict(actions=ROWS,columns=COLS,M=M,states=len(baseline),**sol)
            print(ctx,len(baseline),sol)
    print('trials',len(seen),'responses',actual.most_common(10))
    with (folder/'cover_tables.json').open('x') as f:
        json.dump(dict(model=digest(ROOT/'runs/v03/model/chizuru_ppo.pt'),
             inputs={key:digest(Path(__file__).with_name(key)) for key in ('cover.py','build_cover.py','solve.py')},
             matrix=digest(folder/'matrix.csv'),horizon=DURATION,tables=games),f,indent=1)


def main(folder):
    folder.mkdir(parents=True,exist_ok=False)
    def worker(c):
        with (folder/f'grid-{c}.log').open('xb') as log:
            subprocess.run([sys.executable,'-B',__file__,str(folder),str(c)],stdout=log,stderr=log,check=True)
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(worker,CPUS))
    solve_games(folder)


if __name__=='__main__':
    out=Path(sys.argv[1]).resolve()
    if len(sys.argv)>2:
        collect(out,int(sys.argv[2]))
    else:
        main(out)
