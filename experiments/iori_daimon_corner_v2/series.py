"""Paired full duels or public live display, using the same two frozen AI stacks."""
import contextlib, csv, json, os, shutil, sys, tempfile, subprocess as sp
from pathlib import Path
ROOT=Path(__file__).resolve().parent
OLD=ROOT.parent/'iori_daimon_guard_v1'
BASE=OLD/'fresh10_live'
sys.path.insert(0,str(OLD))
from match import Iori,e,duel,check,digest,V,opening
from watch_guard import Show, FIELDS, save, NOTICE, GOLD, CREAM, MUTED, pg
TABLE=json.loads((ROOT/'policies.json').read_text())
NOTES=dict(smartC='視動作跳 C',upLate='原地晚 C',lateD='後跳晚 D',read='守轉跳 C',jab='下 A 搶先',guard='蹲防頭上揮擊',lowB='下 B 牽制',closeC='近站 C',backC='後跳 C',fastC='後跳早 C',hopD='後跳 D',upC='原地跳 C')
NOTICE.update({'wall_'+k:'版邊　'+v for k,v in NOTES.items()})
NOTICE.update(wall_watch='版邊　觀察起手',wall_escape='投技前兆　原地跳 C')
class WallPlayer(Iori):
    def __init__(self,path,seed):
        path.mkdir()
        env=os.environ.copy()
        env.pop('PYTHONPATH',None)
        env['PYTHONUTF8']='1'
        self.log=(path/'worker.log').open('xb')
        self.p=sp.Popen([sys.executable,'-B','-u',str(ROOT/'wall_worker.py'),str(path),str(seed)],
            stdin=sp.PIPE,stdout=sp.PIPE,stderr=self.log,cwd=path,env=env,creationflags=sp.CREATE_NO_WINDOW)

def freeze():
    check()
    src=json.loads((BASE/'source.json').read_text())
    for p in [OLD/name for name in ('guard.py','ground.py','worker.py','match.py')]+[V/'live21.py',V/'results/frozen.txt',V.parent/'special/iori_adapter.py']:
        assert digest(p)==src[p.name],p
    assert src['viewer']==digest(OLD/'watch_guard.py')
    for name in ['policies.json','policy.py','corner_moves.py','wall_worker.py','series.py']:
        src[name]=digest(ROOT/name)
    src['variant']='corner_v2'
    return src

class WallScreen(Show):
    def start(self,n,prefetch):
        super().start(n,prefetch)
        self.lastwall=None
        self.observations=0
        self.count=0
        self.position=0
    def writerow(self,row):
        if row[5].startswith('wall_') or self.count:
            file=self.path/f'r{self.n:02}'/'bayes.jsonl'
            if row[5].startswith('wall_') or row[1]%6==0:
                with file.open('rb') as log:
                    log.seek(self.position)
                    for line in log:
                        z=json.loads(line)
                        self.observations=z['seen']
                        if z['event']=='choose':
                            self.count+=1
                            self.lastwall=z
                    self.position=log.tell()
        super().writerow(row)
    def text(self,s,x,y,size=20,ink=CREAM,right=False):
        if y==9 and x==20:s='大門五郎   /   專屬打法      vs      八神庵   /   版邊防摔 v2'
        if y==471:s='八神   /   版邊防摔賽局'
        if y==601:
            s=f'{self.count}   /   {self.observations}' if right else '選招  /  貝氏觀測'
        if y==716 and not self.end:
            if self.lastwall:
                z=self.lastwall
                s=f"λ {z['weight']:.0%}" if right else '上次  '+NOTES[z['selected']]
            else:s='等待版邊決策' if not right else ''
        super().text(s,x,y,size,ink,right)

def tally(dest,g):
    events=[json.loads(s) for s in (dest/f"r{g['game']:02}/bayes.jsonl").read_text().splitlines()]
    starts=[x for x in events if x['event']=='choose']
    g.update(corner=len(starts),seen=sum(x['event']=='observe' and x['label']!='censored' for x in events),
             changed=sum(x['weight']>0 and x['pi']!=x['prior_p'] for x in starts))
    save(dest/f"r{g['game']:02}/result.json",g)
    print('RESULT',g,flush=True)

def live(c,r,net,neutral,dest,first):
    prior={digest(p) for root in (OLD,ROOT,V.parent/'special') for p in root.glob('*/*.state')
           if p.parent!=dest and (p.parent/'results.json').exists()}
    plan=[]
    for lag in range(first,first+10):
        opening(c,r,lag)
        state=dest/f'{lag}.state'
        c.save(state)
        sha=digest(state)
        assert sha not in prior
        prior.add(sha)
        ix=lag-119
        plan.append(dict(game=len(plan)+1,lag=lag,ix=ix,state=sha,daimon_seed=9823+ix,iori_seed=29100+ix))
    save(dest/'schedule.json',plan)
    results=[]
    with (dest/'frames.csv').open('x',newline='') as stream,contextlib.ExitStack() as children:
        workers={}
        def start(n):
            workers[n]=children.enter_context(contextlib.closing(WallPlayer(dest/f'r{n:02}',plan[n-1]['iori_seed'])))
        start(1)
        show=WallScreen(c,r,dest,stream)
        try:
            for _ in range(4):c.step(0,0)
            assert show.capture.sound and c._video is not None
            for item in plan:
                n=item['game']
                worker=workers[n]
                worker.ready()
                c.load(dest/f"{item['lag']}.state")
                e.native(c)
                show.start(n,lambda:start(n+1))
                result=duel(c,r,net,neutral,dest,item['ix'],worker,show)
                assert result['specific']==show.specific and result['throw']==show.thrown
                result.update(game=n,video_first=show.first,video_ko=show.total)
                tally(dest,result)
                results.append(result)
                save(dest/'results.json',results)
                for k in range(96 if n!=10 else 180):
                    c.step(0,0);show.draw()
        finally:
            show.finish()

class Writer:
    def __init__(self,n,f):
        self.n=n;self.out=csv.writer(f)
        self.out.writerow(FIELDS)
    def writerow(self,r):
        r[0]=self.n
        self.out.writerow(r)

def paired(c,r,net,neutral,dest,group):
    schedule=json.loads((BASE/'schedule.json').read_text())
    for item in schedule:
        n=item['game']
        if (n-1)%3!=group:continue
        path=BASE/f"{item['lag']}.state"
        assert digest(path)==item['state']
        c.load(path);e.native(c)
        with contextlib.closing(WallPlayer(dest/f'r{n:02}',item['iori_seed'])) as worker:
            worker.ready()
            with (dest/f'r{n:02}/frames.csv').open('x',newline='') as stream:
                result=duel(c,r,net,neutral,dest,item['ix'],worker,Writer(n,stream))
            result['game']=n
            assert all(result[k]==item[k] for k in ['daimon_seed','iori_seed','lag'])
            tally(dest,result)

@e.t.inference_mode()
def main(dest,mode,num):
    src=freeze()
    e.t.set_num_threads(1)
    conf=e.CONF
    for key in ('core','rom','runtime','level8_menu_evidence'):
        assert digest(Path(conf[key]['path']))==conf[key]['sha256']
    net=e.ChainPolicy()
    net.load_state_dict(e.t.load(e.out/'neutral_60.pt',map_location='cpu',weights_only=True)['model'])
    net.eval()
    neutral=e.load_new()
    dll=Path.home()/'.codex/visualizations/2026/09/06/01a07860-680d-7903-8eb1-a74dfb1cd293/daimon_wake_cpu/mid_oki/clark_cross/aes_menu/home.dll'
    dest.mkdir(exist_ok=mode=='pair')
    save(dest/('source.json' if mode=='show' else f'source{num}.json'),src)
    with tempfile.TemporaryDirectory() as td,e.FbneoClient(dll,conf['core']['path'],conf['rom']['path'],conf['system_dir'],td,capture_video=True) as c:
        e.native(c)
        r=e.memory(c)
        if mode=='pair':paired(c,r,net,neutral,dest,num)
        else:live(c,r,net,neutral,dest,num)
if __name__=='__main__':
    assert sys.argv[2] in ('show','pair')
    main(ROOT/sys.argv[1],sys.argv[2],int(sys.argv[3]))
