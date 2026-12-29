"""Shared immutable inputs and isolated outputs for the two recovery conditions."""
import os, sys, csv, json, hashlib, gzip, time
from pathlib import Path
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
ROOT=Path(__file__).resolve().parent
PREV=ROOT.parent/'ordinary_knockdown_gate_v2'
OLD=ROOT.parent/'ordinary_knockdown_gate_v1'
sys.path.insert(0,str(OLD))
import ordinary_trial as base
from ordinary_trial import v,r,COLS,state,sha
base.BR=ROOT/'cache'
r.D=ROOT
def read(p):
    return json.loads(Path(p).read_bytes())
def digest(p):
    return sha(Path(p).read_bytes())
def emit(p,value):
    p=Path(p)
    p.parent.mkdir(exist_ok=True,parents=True)
    raw=(json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False,indent=1)+'\n').encode()
    if p.exists():
        assert p.read_bytes()==raw,f'locked result changed: {p}'
    else:
        tmp=p.with_suffix('.%s.tmp'%os.getpid())
        tmp.write_bytes(raw)
        for i in range(20):
            try:
                os.replace(tmp,p)
                break
            except PermissionError:
                if i==19:raise
                time.sleep(.12)
    return sha(raw)
def put(p,rows):
    base.put(Path(p).resolve(),list(rows))
def get(p):
    return base.get(Path(p).resolve())
def setup():
    base.setup()
def panel(kind):
    if kind=='blind':return read(ROOT/'holdout.json')
    if kind=='dev':pool=read(OLD/'run_gate/development.json')
    else:
        assert kind=='check'
        pool=[x for x in get(OLD/'pilot_manifest.csv') if x['act']=='131' and x['kyo_stock']=='0' and x['wake_zone']=='mid']
    times={x['hit_ram']:int(x['ab']) for x in get(OLD/'oni_wake_probe/ab_recovery.csv')}
    assert len(pool)==(53 if kind=='dev' else 228)
    return [dict(x,ab_at=times[x['hit_ram']]) for x in pool]
def get_module(arm):
    if arm=='normal':import normal_routes as mod
    else:
        assert arm=='ab'
        import ab_routes as mod
    return mod
def options(arm):
    mod=get_module(arm)
    return tuple(mod.AB_OPTIONS if arm=='ab' else mod.OPTIONS)
def folder(arm,kind):
    return ROOT/arm/kind
def load(arm,kind):
    return [z for x in panel(kind) for z in read(folder(arm,kind)/(x['hit_ram']+'.json'))]
