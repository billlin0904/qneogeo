"""Standalone dummy verification, two seats, center and wall, no arcade play."""
from routes import *
from lab import Match,signed,digest
import json,csv,subprocess as sp,concurrent.futures as cf

def test(m,name,defend):
    first,key,jump=ROUTES[name]
    op=Confirm(m,name)
    h0,p0,_,_,gap,_,stock,*_=m.sample()
    assert (h0,p0)==(104,104)
    damage=[]
    old=p0
    acts=[]
    block=False
    form=key in ('236236B','236236D')
    frames=265 if form else 142 if key=='2141236A' else 103
    for t in range(64 if defend else frames):
        pad=op.send(m)
        # Don't walk out of range. Stand guard before j.C and crouch guard for lows.
        guard=(64 if jump and t>=24 else 96 if not jump else 0) if defend else 96 if old<104 else 0
        m.step(pad,flip(guard) if m.face() else guard)
        own,h,x,y,d,q,bar,freeze,_=m.sample()
        if not acts or acts[-1]!=x:acts.append(x)
        if 26<=y<=38 and 0<freeze<128:block=True
        if h<old:damage.append((t+1,x,old-h,q,d))
        old=h
    seq=tuple(z[1] for z in damage)
    counts=[z[3] for z in damage]
    prefix=seq[:len(op.prefix)]==op.prefix and counts[:len(op.prefix)]==list(range(1,1+len(op.prefix)))
    spent=stock-bar
    meter=int(key in ('2141236A','236236B','236236D'))
    cast=key=='#' or FINAL[key] in acts
    combo=len(counts)>0 and counts==list(range(1,len(counts)+1))
    end_ok=(key=='#' and seq==op.prefix) or (len(seq)>len(op.prefix) and
             (form or seq[len(op.prefix)] in {'623A':(128,130),'236A':(169,),'2141236A':(178,),
                                             '214D':(142,),'63214D':(142,)}.get(key,())))
    if defend:
        passed=bool(block and not damage and op.stop==min(op.gates)+1 and spent==0)
        reason='blocked_stop' if passed else 'no_guard_contact' if not block else 'continued'
    else:
        passed=prefix and not op.stop and cast and combo and end_ok and spent==meter
        reason=('true' if passed else 'prefix' if not prefix else 'cancel' if not cast else
                'guard_or_gap' if not combo or block else 'whiff' if not end_ok else 'other')
    return dict(cpu=m.r[m.them+112],seat=m.side+1,route=name,mode='guard' if defend else 'hit_guard',
                gap=gap,pass_test=int(passed),reason=reason,damage=104-old,max_hits=max(counts or [0]),
                meter_before=stock,spent=spent,cast=int(cast),stop=op.stop,block=int(block),
                acts=' '.join(map(str,acts)),events=json.dumps(damage,separators=(',',':')))

def worker(out,roster):
    with Match() as m,out.open('x',encoding='utf8',newline='') as f:
        w=None
        for cpu in roster:
            for side in [0,1]:
                # P2 vs Shingo at lag 152 was already damaged before the first test.
                lag=148 if (cpu,side)==(37,1) else 151+side
                m.dummy(cpu,side,gap=31,lag=lag)
                base=m.dir/'base.state'
                m.c.save(base)
                for stage in ['center','corner']:
                    m.c.load(base)
                    if stage=='corner':
                        for _ in range(270):m.step(64 if side else 128,64 if side else 128)
                        for _ in range(25):m.step(0)
                        edge=signed(m.r,m.them+24)
                        assert edge<=32 or edge>=735,edge
                    stand=m.dir/'stand.state'
                    m.c.save(stand)
                    for jump in (False,True):
                        m.c.load(stand)
                        if jump:
                            for j in range(25):m.step(128 if side else 64)
                            for j in range(18):m.step(0)
                        pos=m.dir/'pos.state';m.c.save(pos)
                        for name,(_,key,air) in ROUTES.items():
                            if jump!=air:continue
                            # The same fixture must support both hit confirms and blocks.
                            for guard in (False,True):
                                m.c.load(pos)
                                m.r[m.me+0x1e2]=int(key in ('2141236A','236236B','236236D'))
                                result=dict(stage=stage,lag=lag,**test(m,name,guard))
                                if w is None:
                                    w=csv.DictWriter(f,fieldnames=list(result));w.writeheader()
                                w.writerow(result)
                f.flush()

def run(dest):
    dest.mkdir(exist_ok=False,parents=True)
    def job(i):
        for j in range(3):
            path=dest/f'p{i}_{j}.csv'
            with path.with_suffix('.log').open('xb') as log:
                rc=sp.call([sys.executable,'-B',__file__,'worker',str(path),*map(str,range(i,38,8))],
                           stdout=log,stderr=sp.STDOUT)
            if not rc:
                with path.open() as f:return list(csv.DictReader(f))
            print('failed shard',i,'attempt',j,flush=True)
        raise RuntimeError(path)
    with cf.ThreadPoolExecutor(8) as ex:rows=[r for b in ex.map(job,range(8)) for r in b]
    merge(dest,rows)

def merge(dest,rows):
    assert len({(r['cpu'],r['seat'],r['stage'],r['route'],r['mode']) for r in rows})==len(rows)==38*8*len(ROUTES)
    with (dest/'trials.csv').open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    approved={}
    for name in ROUTES:
        approved[name]={}
        for stage in ['center','corner']:
            valid=[int(r['cpu']) for r in rows if r['stage']==stage and r['route']==name and int(r['pass_test'])]
            approved[name][stage]=[cpu for cpu in range(38) if valid.count(cpu)==4]
        print(name,*map(len,approved[name].values()))
    (dest/'eligible.json').write_text(json.dumps(dict(approved=approved,trials=digest(dest/'trials.csv'),
       code={k:digest(Path(__file__).parent/k) for k in ('routes.py','validate.py')}),indent=2))
if __name__=='__main__':
    if sys.argv[1]=='worker':worker(Path(sys.argv[2]),list(map(int,sys.argv[3:])))
    elif sys.argv[1]=='recover':
        dest=Path(sys.argv[2])
        def load(path):
            with path.open() as f:return list(csv.DictReader(f))
        rows=[r for i in range(8) for r in load(dest/f'p{i}_0.csv')]
        assert len(rows)==4500 and not any(r['cpu']=='37' and r['seat']=='2' for r in rows)
        worker(dest/'shingo.csv',[37])
        replay=load(dest/'shingo.csv')
        assert replay[:60]==[r for r in rows if r['cpu']=='37']
        merge(dest,rows+replay[60:])
    else:run(Path(sys.argv[1]))
