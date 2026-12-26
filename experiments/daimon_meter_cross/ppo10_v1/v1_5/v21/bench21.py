"""The same 5,100 FBNeo openings as v1.9 and v2.0. No takeover, scripted input or meter edit."""
import engine18
from engine18 import *
from live21 import Live
B21=Path(__file__).resolve().parent
engine18.Live=Live
def run(c,r,net,neutral):
    shard,n=map(int,sys.argv[2:4])
    smoke=sys.argv[1]=='smoke'
    dest=B21/('smoke' if smoke else 'runs')
    dest.mkdir(exist_ok=True)
    assert engine18.fight.__globals__['Live'] is Live
    for pos in (list(range(30,32))+[0,1,18,19,22,23,68,69,100,101])[shard::n] if smoke else range(shard,5100,n):
        rep,k=divmod(pos,102);i=102*rep+(k+7*rep)%102
        rep,k=divmod(i,102);idx,side=divmod(k,2);cpu,ex=roster[idx]
        lag=(147 if smoke else 150)+rep;seed=170000+rep
        file=dest/f'{i:04d}.json'
        if file.exists():continue
        st=Path(engine18.tmp)/'opening.state'
        setup(c,r,side,lag,cpu,ex)
        c.save(st);c.load(st)
        sha=hashlib.sha256(bytes(r)).hexdigest()
        if not smoke:
            ref=json.loads((B21.parent/'v19'/'runs'/file.name).read_bytes())
            assert (i,sha,seed,side,lag,cpu,ex)==tuple(ref[k] for k in ('id','sha','seed','side','lag','cpu','ex'))
            ref20=json.loads((B21.parent/'v20'/'runs'/file.name).read_bytes())
            assert all(ref20[k]==ref[k] for k in ('id','sha','seed','side','lag','cpu','ex'))
        rows=fight(c,r,net,neutral,side,seed)
        f,_,_,hp,opp=rows[-1][:5]
        with gzip.open(file.with_suffix('.csv.gz'),'wt',encoding='utf8',newline='',compresslevel=1) as h:
            w=csv.writer(h);w.writerow('frame pad action hp opp d p dx px dy meter enemy_meter time_bcd events'.split());w.writerows(rows)
        if hp<=opp:shutil.copyfile(st,file.with_suffix('.state'))
        rec=dict(id=i,cpu=cpu,ex=ex,side=side,lag=lag,seed=seed,sha=sha,hp=hp,opp=opp,frames=f,
                 outcome='W' if hp>opp else 'L' if hp<opp else 'D',trace=digest(file.with_suffix('.csv.gz')))
        file.with_suffix('.part').write_text(json.dumps(rec));file.with_suffix('.part').replace(file)
        print('game',i,f,flush=True)
if __name__=='__main__':launch(run)
