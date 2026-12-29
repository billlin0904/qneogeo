"""Chizuru 63214X + 214Y input branches. Only the dummy setup changes RAM."""
from pathlib import Path
import sys,subprocess,csv,json,concurrent.futures
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'wake01'))
from link import Match,ROOT,fixture,put,mask,flip,signed,digest,word,hp
OUT=ROOT/'runs/norito01'
KEYS='ABCD'
def inputs(k,tap=17,end='',at=26,guard='',jump=-1,starter=''):
    p=[0]*160;o=[0]*160;t=0
    if starter=='5C':
        put(p,2,'C',3);t=6
    if starter=='2B':
        put(p,0,'2',27);put(p,2,'2B',2);put(p,20,'2A',3);t=25
    if k:
        put(p,t,'63214'+k)
        if tap:put(p,t+tap,k,3)
        if end:put(p,t+at,'214'+end)
    if jump>=0:
        put(o,jump,guard,12)
        put(o,jump+12,'1',125)
    elif guard:put(o,0,guard,145)
    return p,o
def run(m,k,tap=17,end='',at=26,guard='',jump=-1,starter='',video=None):
    m.c.load(m.dir/'branch.state')
    start=m.gap()
    p,o=inputs(k,tap,end,at,guard,jump,starter)
    before=signed(m.r,m.me+24)
    last=104;damage=[];acts=[];air_start=0;recover=0
    old=-1
    for i in range(128 if video or end or jump>=0 else 112):
        # Permit the first hit of a combo, then hold down-back on all remaining frames.
        v=96 if starter and last<104 else o[i]
        g=flip(v) if m.face() else v
        z=p[i] if not m.side else flip(p[i])
        height=216-signed(m.r,m.them+38);prior=word(m.r,m.them+114)
        m.step(z,g)
        a,h,x,y,d,q,b,f,_=m.sample()
        if x!=old:
            acts.append([i+1,x])
            if x==0 and old>=141 and not recover:recover=i+1
        old=x
        if not air_start and 3<=y<=19 and signed(m.r,m.them+38)<216:air_start=i+1
        if h<last:damage.append([i+1,x,y,last-h,q,d,height,prior])
        last=h
        if video:video(m,i+1,damage)
    first=damage[0] if damage else None
    return dict(cpu=m.r[m.them+112],seat=m.side+1,start=start,starter=starter,base=k,retap=tap,
       follow=end,follow_start=at if end else '',guard=guard,jump=jump,air_start=air_start,recovery=recover,
       dx=(signed(m.r,m.me+24)-before)*(1-2*m.side),gap=d,loss=104-last,peak=max([s[4] for s in damage] or [0]),
       blocked=int(any(s[4]==0 and 26<=s[2]<=38 for s in damage)),
       cast=int(any(153<=x<=158 for _,x in acts)),
       air_follow=int(bool(first and 153<=first[1]<=158 and first[4]==1 and first[6]>0 and 3<=first[7]<=19)),
       events=json.dumps(damage,separators=(',',':')),acts=json.dumps(acts,separators=(',',':')))
def shard(cpu,side,out):
    with Match() as m,out.open('x',newline='') as f:
        w=None
        def add(tag,*v,**opts):
            nonlocal w
            row=run(m,*v,**opts);row.update(test=tag,wall=wall,back=back)
            if w is None:w=csv.DictWriter(f,fieldnames=list(row));w.writeheader()
            w.writerow(row)
        path=m.dir/'branch.state'
        for wall in (0,1):
            back=0
            fixture(m,cpu,side,wall,0);m.c.save(path)
            initial=m.dir/'initial.state';m.c.save(initial)
            for starter in ('5C','2B'):
                for k in ('',*KEYS):add('confirm',k,tap=16,starter=starter)
            for back in ([0,10,25,40,55] if wall else [25]):
                m.c.load(initial)
                if back:
                    for j in range(back):m.step(128 if side else 64)
                    for j in range(18):m.step(0)
                m.c.save(path)
                if wall:
                    for k in KEYS:
                        for tap in [0,17,22,27,32]:
                            for guard in (['','4','1'] if tap==17 or back==25 else ['']):
                                add('base',k,tap,guard=guard)
                    if back!=25:continue
                    for k in KEYS:
                        for end in KEYS:
                            for at in [21,26,31,36,41]:
                                add('follow',k,17,end,at)
                    for k in KEYS:
                        for end in ('AC' if k in 'AC' else 'BD'):
                            for guard in ('4','1'):
                                add('follow_guard',k,17,end,26,guard=guard)
                for k in 'AB':
                    for jump in [5,9,13,17,21,25]:
                        for air in ['7','8']:
                            for end in (['','A','C'] if k=='A' else ['','B','D']):
                                add('jump',k,17,end,26 if k=='A' else 31,air,jump)
                f.flush()
def main():
    OUT.mkdir()
    old=[p for f in ['v01','v02','wake01'] for p in (ROOT/'runs'/f).rglob('*') if p.is_file()]
    hist={str(p.relative_to(ROOT)):digest(p) for p in old}
    (OUT/'history.json').write_text(json.dumps(hist,indent=2))
    def task(i):
        cpu=(0,27,2)[i//2];side=i%2
        path=OUT/f'{cpu}-{side}.csv'
        with path.with_suffix('.log').open('xb') as f:
            subprocess.run([sys.executable,'-B',__file__,str(cpu),str(side),str(path)],stdout=f,stderr=f,check=True)
        with path.open() as f:return list(csv.DictReader(f))
    with concurrent.futures.ThreadPoolExecutor(6) as ex:rows=sum(ex.map(task,range(6)),[])
    with (OUT/'trials.csv').open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    print(len(rows),len(old))
    assert all(digest(ROOT/f)==h for f,h in hist.items())
if __name__=='__main__':
    if len(sys.argv)>1:shard(int(sys.argv[1]),int(sys.argv[2]),Path(sys.argv[3]))
    else:main()
