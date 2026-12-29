"""Multi-process verification in isolation. A failed shard never qualifies a move."""
from lab import *
from options import ROUTES
import csv, concurrent.futures as cf,subprocess as sp

def verify(dest,workers=8):
    dest.mkdir(parents=True,exist_ok=False)
    def job(i):
        for attempt in range(3):
            out=dest/f'part{i}-{attempt}'
            with out.with_suffix('.log').open('xb') as log:
                rc=sp.call([sys.executable,'-B',str(ROOT/'verify.py'),str(out),*map(str,range(i,38,workers))],
                           stdout=log,stderr=sp.STDOUT)
            if rc==0:
                with (out/'trials.csv').open(encoding='utf8') as f:return list(csv.DictReader(f))
            print('failed verification shard',i,attempt,rc,flush=True)
        raise RuntimeError(out)
    with cf.ThreadPoolExecutor(workers) as ex:
        rows=[r for batch in ex.map(job,range(workers)) for r in batch]
    assert len(rows)==len({(r['route'],r['cpu'],r['seat'],r['mode']) for r in rows})==38*4*len(ROUTES)
    with (dest/'trials.csv').open('x',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    verified={}
    for name in ROUTES:
        sub=[r for r in rows if r['route']==name and int(r['valid'])]
        verified[name]=[c for c in range(38) if sum(int(r['cpu'])==c for r in sub)==4]
        print(name,len(verified[name]),'of 38, cases',len(sub),flush=True)
    (dest/'verified.json').write_text(json.dumps(dict(verified=verified,sha={p:digest(ROOT/p)
        for p in ['combos.csv','lab.py','options.py','verify.py','batch.py']},trials=digest(dest/'trials.csv')),indent=2))
if __name__=='__main__':verify(Path(sys.argv[1]))
