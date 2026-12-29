"""Measure actual wake-up choices against controlled inputs, no policy changes."""
from link import *
from lab import signed

def baseline(m):
    for i in range(53):
        p=32 if i<2 else 544 if i<8 else 0
        m.step(p if m.face() else flip(p))
    s=m.dir/'wake.state';m.c.save(s)
    last=m.sample()[1]
    assert 0<last<104
    up=False
    for t in range(80):
        m.step(0)
        y=m.sample()[3]
        if y==72:up=True
        elif up:
            assert y==0
            m.c.load(s)
            # 'w' is the first free frame with no inputs. Super-freeze is measured separately.
            return s,t,last
    raise RuntimeError('no recovery')
OPTIONS=['low_seal','low_clone','overhead','cancel6A','early6C','late6C','late6D','tick6C',
         'hopD','hopB','hop2B','longD','longB','long2B','cloneA','cloneC','cloneA_tA','cloneA_tC',
         'formationB','formationD','formationB_low','formationB_high','formationB_throw','bait']
def inputs(name,w):
    p=[0]*248;gates={}
    if not name.startswith(('clone','long')):put(p,0,'6',25)
    if name.startswith('low') or name=='tick6C':
        a=w-10
        put(p,a,'2',30);put(p,a+2,'2B',2)
        if name=='tick6C':
            put(p,w+17,'6',22);put(p,w+36,'6C')
        else:
            put(p,a+20,'2A',3)
            gates[a+20]=[(97,1)]
            if name=='low_seal':put(p,a+24,'2141236A');gates[a+36]=[(97,1),(88,2)]
            else:put(p,a+25,'63214A');put(p,a+41,'A',3);gates[a+33]=[(97,1),(88,2)]
    elif name=='overhead':put(p,w-24,'6A')
    elif name=='cancel6A':
        put(p,w-8,'2',12);put(p,w-6,'2C',3);put(p,w+3,'6A')
    elif name in ('early6C','late6C','late6D'):put(p,w-4 if name=='early6C' else w+6,name[-2:])
    elif name.startswith(('hop','long')):
        small=name.startswith('hop')
        t=w-(30 if small else 38)
        p[t:]=[0]*(248-t)
        put(p,t,'9',2 if small else 12)
        put(p,t+(18 if small else 30),name[3:] if small else name[4:],3)
        if name=='hopD':
            put(p,t+45,'C',4);put(p,t+55,'6A')
    elif name.startswith('clone'):
        k=name[5]
        put(p,w-19,'63214'+k);put(p,w-2,k,3)
        if '_t' in name:put(p,w+3,'214'+name[-1])
    elif name.startswith('formation'):
        put(p,w-23,'236236'+name[9])
        if name.endswith('low'):
            put(p,w+30,'2',15);put(p,w+32,'2B',3)
        if name.endswith('high'):put(p,w+31,'6A')
        if name.endswith('throw'):put(p,w+64,'6C')
    elif name=='bait':put(p,w-4,'1',140)
    return p,gates

def recover(m,s,p):
    m.c.load(s)
    seen=False
    for t in range(120):
        m.step(flip(p[t]) if m.side else p[t])
        if m.sample()[3]==72:seen=True
        elif seen:return t
    raise RuntimeError('did not recover')

def trial(m,s,w,h0,route,defense,p,gates,unlock):
    m.c.load(s)
    ot=[0]*248;auto=False
    if defense in ('stand','low','fixed','reverse'):
        put(ot,w-13,'1' if defense=='low' else '6' if defense=='reverse' else '4',170)
        auto=defense in ('stand','low')
    if defense=='jab':
        put(ot,unlock-8,'2',28)
        for i in range(-4,18,4):put(ot,unlock+i,'2A',2)
    if defense=='jump':put(ot,w-10,'8',22)
    if defense.startswith('dp'):
        put(ot,unlock-8,'623'+defense[-1]);put(ot,unlock+8,'1',157)
        auto=True
    hits=[];guards=[];acts=[];enemy=[];seen=[]
    old=h0;selfold=104;selfd=[];cross=None;throw=False;block=False;halt=False
    gap0=m.gap();first_side=m.face();air=False
    for t in range(w+131):
        if t in gates and seen!=gates[t]:halt=True
        k=0 if halt else p[t]
        face=m.face() if auto else first_side
        m.step(flip(k) if m.side else k,flip(ot[t]) if face else ot[t])
        h,v,x,y,d,q,b,f,z=m.sample()
        a=t-unlock
        if not acts or acts[-1][1]!=x:acts.append([a,x])
        if not enemy or enemy[-1][1]!=y:enemy.append([a,y])
        delta=signed(m.r,m.them+24)-signed(m.r,m.me+24)
        turned=delta!=0 and (delta>0)!=first_side
        if turned and cross is None:cross=a
        if y==424 and x in (208,209,210):throw=True
        if v<old:
            hits.append([a,x,y,old-v,q,d,int(turned)])
            seen.append((x,q))
        if h<selfold:selfd.append([a,x,y,selfold-h])
        # A damaged guard pose may persist for one frame. Positive RUSH wins.
        guarding=q==0 and 26<=y<=38 and (0<f<128 or 0<m.r[m.them+0x125]<128 or v<old)
        if guarding and not block:guards.append([a,x,y,d,int(turned)])
        block=guarding;old=v;selfold=h
    enemy_cast=next((a for a,y in enemy if y in (128,129)),None)
    return dict(cpu=m.r[m.them+112],seat=m.side+1,route=route,defense=defense,gap=gap0,
                wake=w+54,freeze_delay=unlock-w,enemy_dp=enemy_cast,cross=cross,throw=int(throw),
                full=int(any(q>0 for _,x,y,loss,q,d,c in hits) or throw),blocked=int(bool(guards)),
                peak=max([v[4] for v in hits] or [0]),enemy_loss=h0-v,own_loss=104-h,spent=1-b,
                final_gap=d,hits=json.dumps(hits),guards=json.dumps(guards),hurt=json.dumps(selfd),
                mine=json.dumps(acts),theirs=json.dumps(enemy))
def job(dest,cpu,side):
    with Match() as m,dest.open('x',newline='') as f:
        wri=None
        for wall in (0,1):
            fixture(m,cpu,side,wall,0)
            s,w,h0=baseline(m)
            for name in OPTIONS:
                p,gates=inputs(name,w)
                unlock=recover(m,s,p) if name.startswith('formation') else w
                ds=['idle','stand','low','jab','jump']
                if cpu!=2:ds+=['dpA','dpC']
                if name.startswith(('hop','long')):ds+=['fixed','reverse']
                for defense in ds:
                    row=trial(m,s,w,h0,name,defense,p,gates,unlock);row['wall']=wall
                    if not wri:wri=csv.DictWriter(f,fieldnames=list(row));wri.writeheader()
                    wri.writerow(row)
                f.flush()
def main():
    root=OUT/'oki_verified';root.mkdir()
    def piece(i):
        cpu=(0,27,2)[i//2];side=i%2
        dest=root/f'c{cpu}_{side}.csv'
        with dest.with_suffix('.log').open('xb') as f:
            subprocess.run([sys.executable,'-B',__file__,str(dest),str(cpu),str(side)],stdout=f,stderr=f,check=True)
        with dest.open() as f:return list(csv.DictReader(f))
    with concurrent.futures.ThreadPoolExecutor(6) as ex:rows=sum(ex.map(piece,range(6)),[])
    assert len(rows)==4*(19*len(OPTIONS)+12*3)
    with (OUT/'oki_verified.csv').open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    print(len(rows))
if __name__=='__main__':
    if len(sys.argv)>1:job(Path(sys.argv[1]),*map(int,sys.argv[2:]))
    else:main()
