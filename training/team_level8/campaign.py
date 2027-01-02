"""Unattended native AES Team Play. Never load states here. A launch is one credit."""
import argparse, csv, json, os, shutil, subprocess as sp, sys, time
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
from hashlib import sha256

HERE = Path(__file__).resolve().parent
for var in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[var]='1'

def identity(policy):
    paths=[HERE/k for k in ('team.py','broadcast.py','controller.py','after_guard.py','height_guard.py','iori_defense.py')]
    if policy:
        paths.extend([HERE/'response_game.py',policy])
    return {f.name:sha256(f.read_bytes()).hexdigest() for f in paths}

def launch(dest,delay,policy):
    import team as t
    from broadcast import match
    t.cv2.setNumThreads(1)
    t.torch.set_num_threads(1)
    start=time.monotonic()
    dest.mkdir()
    meta=dict(mode='AES TEAM PLAY',intro=t.INTRO,level=8,seed=t.SEED,menu=t.KEYS,
              delay=delay,order=t.ORDER,hashes=identity(policy),model=t.digest(t.MODEL/'model/chizuru_ppo.pt'))
    if meta['hashes']!=json.loads((dest.parent/'protocol.json').read_bytes())['hashes']:
        raise RuntimeError('source modified during batch')
    t.save(dest/'manifest.json',meta)
    with ExitStack() as stack:
        team=t.Team(dest,stack)
        if policy:
            from response_game import Policy
            team.adapt=Policy(policy, stack.enter_context((dest/'choices.jsonl').open('x',encoding='utf8',buffering=1)))
        m=stack.enter_context(t.Match(True))
        m.side,m.me,m.them=0,0x8100,0x8300
        for _ in range(t.INTRO):m.step(0)
        with (dest/'frames.csv').open('x',newline='',encoding='utf8') as log:
            result=match(dest,m,team,None,log,delay)
    last=result[-1]
    assert last['points'][1]==3 or (last['boss'] and last['points'][0]==1)
    t.save(dest/'finish.json',dict(delay=delay,clear=bool(last['boss'] and last['hp']>last['enemy_hp']),
        stages=last['stage'],rounds=len(result),wins=sum(z['outcome']=='W' for z in result),
        opening=result[0]['cpu'],seconds=round(time.monotonic()-start,2),frames=t.digest(dest/'frames.csv')))

def batch(dest,delays,workers,policy):
    if len(set(delays))!=len(delays) or not all(0<=x<=360 for x in delays):raise ValueError(delays)
    dest.mkdir(parents=True)
    src=dest/'source'
    src.mkdir()
    for f in HERE.glob('*.py'):shutil.copyfile(f,src/f.name)
    if policy:
        shutil.copyfile(policy,src/'matrix.json')
        policy=src/'matrix.json'
    (dest/'protocol.json').write_text(json.dumps(dict(delays=delays,hashes=identity(policy),
        base=sp.check_output(['git','rev-parse','HEAD'],cwd=HERE,text=True).strip()),indent=2),encoding='utf8')
    def run(d):
        path=dest/f'd{d:03d}'
        cmd=[sys.executable,'-X','utf8','-B','-u',str(Path(__file__).resolve()),str(path),str(d),'--one']
        if policy:cmd.extend(['--policy',str(policy)])
        with path.with_suffix('.log').open('xb') as f:
            p=sp.run(cmd,stdout=f,stderr=sp.STDOUT,cwd=HERE,creationflags=getattr(sp,'CREATE_NO_WINDOW',0))
        if p.returncode:
            print('ERROR',d,path.with_suffix('.log').read_text(encoding='utf8',errors='replace')[-650:],flush=True)
            return False
        print('FINISH',json.loads((path/'finish.json').read_bytes()),flush=True)
        return True
    with ThreadPoolExecutor(max_workers=workers) as pool:
        if not all(list(pool.map(run,delays))):raise RuntimeError('See individual logs')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('dir',type=Path)
    p.add_argument('delays',nargs='+',type=int)
    p.add_argument('--workers',type=int,default=4)
    p.add_argument('--policy',type=Path)
    p.add_argument('--one',action='store_true')
    a=p.parse_args()
    if a.one:launch(a.dir.resolve(),a.delays[0],a.policy)
    else:batch(a.dir.resolve(),a.delays,a.workers,a.policy)
