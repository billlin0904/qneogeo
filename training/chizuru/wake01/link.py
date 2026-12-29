"""Original '98, Chizuru jump-in and clone link tests. Practice inputs only."""
import sys,csv,json,subprocess,concurrent.futures
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from lab import Match,ROOT,mask,flip,signed,word,hp,bcd,digest
from options import motion

OUT=ROOT/'runs/wake01'
def fixture(m,cpu,side,wall,back=25):
    m.dummy(cpu,side,lag=148 if (cpu,side)==(37,1) else 151+side,stock=1)
    if wall:
        for _ in range(270):m.step(64 if side else 128,64 if side else 128)
        for _ in range(25):m.step(0)
        edge=signed(m.r,m.them+24)
        assert edge<=32 or edge>=735,edge
    if back:
        for _ in range(back):m.step(128 if side else 64)
        for _ in range(18):m.step(0)
    assert m.sample()[:2]==(104,104)
def put(p,t,key,n=None):
    v=motion(key) if n is None else [mask(key)]*n
    p[t:t+len(v)]=v

ROUTES=['2A_'+k for k in 'ABCD']+['2A_direct','2C_A','2C6A_A','5C_A']
def plan(route):
    normal,k=route.split('_')
    p=[0]*200
    put(p,0,'9',2);put(p,18,'C',3)
    put(p,38,normal[0],12);put(p,40,normal[:2],3)
    # Number of consecutive hits required before the next button.
    checks={40:1}
    order=[122,{'2A':88,'2C':106,'5C':98}[normal[:2]]]
    if k=='direct':
        put(p,44,'2141236A');checks[56]=2
    else:
        t=45
        if '6A' in normal:
            put(p,51,'6A');checks[51]=2
            order.append(212);t=70
        put(p,t,'63214'+k);checks[t+8]=len(order)
        put(p,t+16 if t==45 else 90,k,3)
        order.append(142)
        when=86 if t==45 else 109
        put(p,when,'2141236A');checks[when]=len(order)
    return p,checks,order+[178]
BOOK={k:plan(k) for k in ROUTES}
def run(m,route,mode,render=None):
    p,checks,order=BOOK[route]
    side=m.side
    initial=m.gap()
    old=104;seen=[];damage=[];blocks=[];acts=[];stop=0
    bs=False
    # 'force' deliberately submits the super even when the clone was blocked.
    for t in range(225 if render else 80 if mode=='guard' else 182):
        if t in checks and not stop and (mode!='force' or checks[t]<=2):
            n=checks[t]
            if seen!=list(zip(order[:n],range(1,n+1))):stop=t+1
        k=p[t] if not stop and t<len(p) else 0
        g=(64 if t>=24 else 0) if mode=='guard' else 96 if old<104 else 0
        raw=flip(k) if side else k
        other=flip(g) if m.face() else g
        m.step(raw,other)
        own,h,x,y,d,q,bar,f,_=m.sample()
        if not acts or acts[-1]!=x:acts.append(x)
        block=26<=y<=38 and (0<f<128 or 0<m.r[m.them+0x125]<128 or h<old)
        if block and not bs:blocks.append([t+1,x,y])
        bs=block
        if h<old:
            seen.append((x,q));damage.append([t+1,x,y,d,h,q,bar])
        old=h
        if render:render(m,t+1,raw,other,damage,blocks)
    valid=seen==list(zip(order,range(1,len(order)+1))) and bar==0 and 176 in acts and not blocks and not stop
    if mode=='guard':valid=bool(stop==41 and blocks and not damage and bar==1)
    return dict(cpu=m.r[m.them+112],seat=side+1,route=route,mode=mode,gap=initial,
                success=int(valid),peak=max([q for x,q in seen] or [0]),spent=1-bar,stop=stop,
                damage=104-h,acts=' '.join(map(str,acts)),hits=json.dumps(damage),blocks=json.dumps(blocks))
def worker(path,roster):
    with Match() as m,path.open('x',newline='') as f:
        w=None
        for cpu in roster:
            for side in (0,1):
                for wall in (0,1):
                    fixture(m,cpu,side,wall)
                    s=m.dir/'branch.state';m.c.save(s)
                    for route in ROUTES:
                        for mode in (['force','confirm','guard'] if route.startswith('2A_') and route!='2A_direct' else ['confirm','guard']):
                            m.c.load(s)
                            row=run(m,route,mode);row['wall']=wall
                            if not w:w=csv.DictWriter(f,fieldnames=list(row));w.writeheader()
                            w.writerow(row)
                    f.flush()
def shard(i):
    for j in range(3):
        path=OUT/'parts'/f'{i}-{j}.csv'
        with path.with_suffix('.log').open('xb') as f:
            rc=subprocess.call([sys.executable,'-B',__file__,str(path),*map(str,range(i,38,8))],stderr=f,stdout=f)
        if not rc:
            with path.open() as f:return list(csv.DictReader(f))
    raise RuntimeError(path)
def main():
    (OUT/'parts').mkdir()
    with concurrent.futures.ThreadPoolExecutor(8) as pool:rows=sum(pool.map(shard,range(8)),[])
    assert len({tuple(r[k] for k in ('cpu','seat','wall','mode','route')) for r in rows})==len(rows)==38*4*20
    with (OUT/'links.csv').open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    for name in ROUTES:
        print(name,[(g,wall,sum(int(r['success']) for r in rows if r['mode']==g and r['route']==name and int(r['wall'])==wall)) for g in ('confirm','guard') for wall in (0,1)])
if __name__=='__main__':
    if len(sys.argv)>1:worker(Path(sys.argv[1]),list(map(int,sys.argv[2:])))
    else:main()
