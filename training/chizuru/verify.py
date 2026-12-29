"""Gate training on damage, combo continuity, move identity and meter. No CPU match here."""
from lab import *
from options import *
import csv, collections, sys

# Actual animation at each HP event. The clone in formation can tick while the player moves.
EXPECTED={'low_dp':[97,88,128,130],'quick':[106,169],'mid_clone':[106,212,142],
          'kick_clone':[107,212,142],'wall_clone':[106,212,142,157],
          'low_seal':[97,88,178],'seal':[106,212,178],'wall_seal':[107,212,142,178],
          'formation':[107,212,122,107,122,116],'slide':[217,106,212,178]}

def trial(m,name,mode):
    op=Option(m,name)
    before=m.sample()
    hits=[]
    acts=[]
    last=104
    for t in range(300 if name=='formation' else 154):
        k=op.next(m)
        guard=(mode=='guard' or last<104)
        other=(160 if m.face() else 96) if guard else 0
        m.step(k or 0,other)
        h,p,x,y,d,q,bar,*_=m.sample()
        if not acts or x!=acts[-1]:acts.append(x)
        if p<last:hits.append([t+1,x,last-p,q])
        last=p
    seq=[event[1] for event in hits]
    if name=='formation':
        seq=[x for _,x,d,_ in hits if d>1]
    chain=bool(hits) and [i[3] for i in hits]==list(range(1,len(hits)+1))
    if mode=='guard':
        valid=not hits and op.cancelled and bar==before[6] and op.i==min(op.gates)
    else:
        valid=(chain and not op.cancelled and seq==EXPECTED[name] and
               (not int(ROUTES[name]['meter']) or (bar==0 and (187 if name=='formation' else 176) in acts)))
    return dict(route=name,cpu=m.r[m.them+112],seat=m.side+1,mode=mode,gap=before[4],
                valid=int(valid),damage=104-last,combo=max([v[-1] for v in hits] or [0]),
                spent=before[6]-bar,stopped=int(op.cancelled),sent=op.i,
                events=json.dumps(hits,separators=(',',':')),acts=' '.join(map(str,acts)))

def run(dest,roster):
    dest.mkdir(parents=True,exist_ok=False)
    rows=[]
    with Match() as m:
        cache=m.dir/'verify.state'
        for enemy in roster:
            for side in [0,1]:
                for placement in ('mid','corner','tip'):
                    m.dummy(enemy,side,gap=190 if placement=='tip' else 31,lag=147+side)
                    if placement=='corner':
                        for _ in range(270):m.step(64 if side else 128,64 if side else 128)
                        for _ in range(25):m.step(0)
                        edge=signed(m.r,m.them+24)
                        assert edge<=32 or edge>=735,edge
                    if placement=='tip':
                        for _ in range(2):m.step(128 if side else 64)
                    m.c.save(cache)
                    for name,spec in ROUTES.items():
                        if (spec['position'] if spec['position'] in ('corner','tip') else 'mid')!=placement:continue
                        for mode in ['hit_guard','guard']:
                            m.c.load(cache)
                            m.r[m.me+0x1e2]=int(spec['meter'])
                            rows.append(trial(m,name,mode))
    with (dest/'trials.csv').open('x',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    verified={}
    for name in ROUTES:
        sub=[r for r in rows if r['route']==name]
        ok=[r for r in sub if r['valid']]
        passed=[c for c in {r['cpu'] for r in sub} if sum(r['cpu']==c for r in ok)==4]
        verified[name]=sorted(passed)
        print(name,len(ok),len(sub),sorted(passed),flush=True)
    (dest/'verified.json').write_text(json.dumps(dict(verified=verified,sha={p:digest(ROOT/p)
        for p in ['combos.csv','lab.py','options.py','verify.py']},trials=digest(dest/'trials.csv')),indent=2))
if __name__=='__main__':
    run(Path(sys.argv[1]),[int(s) for s in sys.argv[2:]] or [2,0,27,20,15])
