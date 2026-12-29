"""KOF98 P1 Daimon and P2 Iori. Read-only imports from the verified v4 exhibition."""
import json,sys,csv,os,subprocess as sp,contextlib
from pathlib import Path
from types import SimpleNamespace
from space_game import Space,clock
ROOT=Path(__file__).resolve().parent
V4=ROOT.parent/'iori_daimon_corner_v4'
INCIDENT=V4/'one-20261227-211132-246219'
# Keep the arena's own probe ahead of v4's offline replay probe.
v2=ROOT.parent/'iori_daimon_corner_v2'
sys.path.insert(0,str(v2))
import series as base
sys.path.insert(0,str(V4))
import direct,match,watch_guard
from live21 import Live,free,release
from neutral_game import Neutral
import neutral_game
assert Path(neutral_game.__file__).parent.name=='v17'
direct.previous=base.freeze
def freeze():
    src=direct.freeze()
    assert src==json.loads((V4/'show10/source.json').read_bytes())
    src.update(variant='space_v5')
    for name in ('actions.py','space_game.py','p2.py','live5.py','equilibria.json','matrix.py','states.py','launch.ps1'):
        src[name]=base.digest(ROOT/name)
    return src
def actor(r,x,a):
    def signed(b):return b-256 if b>127 else b
    return SimpleNamespace(character=a.character,animation=a.animation,hp=a.hp,x=a.x,
        y=int.from_bytes(r[x+38:x+40],'little',signed=True),
        routine=int.from_bytes(r[x:x+2],'little')*65536+int.from_bytes(r[x+2:x+4],'little'),
        hitstop=signed(r[x+0x125]),contact_flags=r[x+0xe2])
class P1(Live):
    def __init__(self,net,seed,belief):
        super().__init__(net,seed,belief)
        self.space=Space('d',seed,self.event)
    def event(self,x):
        self.events.append('range:'+x['event']+':'+x.get('selected',x.get('label','')))
        print(json.dumps(x),file=P1.stream)
    def pad(self,e,decide):
        # match.duel exchanges the two fighter blocks for P1's policy only.
        d=actor(e.r,0x8300,e.d)
        i=actor(e.r,0x8100,e.p)
        g=self.space
        g.watch(d,i)
        if g.t>=P1.start:
            safe=(not self.r20 and not self.reply.shield and free(self) and
                  not getattr(self,'wave',None) and not getattr(self,'wave_brake',None)
                  and not getattr(getattr(self,'jump17',None),'active',None)
                  and not getattr(getattr(self,'counters',None),'keys',None)
                  and (not self.bot.pending or self.bot.action in ('stand_guard','low_guard')))
            key=g.use(d,i,clock(e.r[0xa83b]),safe)
            if key is not None:
                if g.move.age==0:release(self)
                self.action=g.tag
                return key
        return super().pad(e,decide)
class P2(match.Iori):
    def __init__(self,path,seed):
        path.mkdir()
        self.work=path
        env=os.environ.copy()
        env.pop('PYTHONPATH',None)
        env['PYTHONUTF8']='1'
        self.log=(path/'worker.log').open('xb')
        self.p=sp.Popen([sys.executable,'-B','-u',str(ROOT/'p2.py'),str(path),str(seed),str(P2.start)],
                stdin=sp.PIPE,stdout=sp.PIPE,stderr=self.log,cwd=path,env=env,creationflags=sp.CREATE_NO_WINDOW)

def paired_duel(c,r,net,neutral,dest,ix,worker,writer):
    with (worker.work/'daimon.jsonl').open('x',buffering=1) as f:
        P1.stream=f
        return match.duel(c,r,net,neutral,dest,ix,worker,writer)

def check(c,r,net,neutral,dest,first):
    item=json.loads((INCIDENT/'schedule.json').read_bytes())[0]
    path=INCIDENT/'160.state'
    assert base.digest(path)==item['state']
    base.save(dest/'schedule.json',[item])
    c.load(path)
    base.e.native(c)
    with contextlib.closing(P2(dest/'r01',item['iori_seed'])) as worker:
        worker.ready()
        with (dest/'frames.csv').open('x',newline='') as f:
            result=paired_duel(c,r,net,neutral,dest,item['ix'],worker,base.Writer(1,f))
    result['game']=1
    base.tally(dest,result)
    base.save(dest/'results.json',[result])
    before=list(csv.DictReader((INCIDENT/'frames.csv').open()))
    after=list(csv.DictReader((dest/'frames.csv').open()))
    n=min(P1.start,P2.start)-1
    assert before[:n]==after[:n] and len(after)>=n
    print('prefix verified',n,'frames',len(after),flush=True)

def messages():
    base.NOTES.update(jumpC='避投跳 C',rollC='前 AB 換邊',gc10='取消 AB +10',gc11='取消 AB +11',hold='續守')
    base.NOTICE.update(ab_step='滾後微步確反',ab_forward='前 AB 換邊',ab_cancel='防禦取消 AB',ab_closeC='換邊近 C',
                       ab_6A='確認前 A',ab_rekka='重葵花',ab_jumpC='避投跳 C',ab_punish='換邊抓收招　近 C',ab_stay='滾後地面防守',
                       tech_range='遠距離　取消拆投',gap_waveC='重闇拂',gap_checkC='站 C 攔截',gap_cover='守距觀察',
                       gap_stepB='步進下 B',gap_hopC='前跳 C')
    watch_guard.MOVES.update(gap_roll='前 AB 閃身',gap_hopD='前跳 D',gap_stepD='步進站 D',gap_cover='守距觀察',gap_dash='短衝煞車')
class View(direct.Screen):
    def start(self,n,prefetch):
        super().start(n,prefetch)
        base.pg.display.set_caption("KOF '98   /   DAIMON vs IORI   /   V5   /   10 ROUNDS   /   REC")
        self.cnt=[0,0]
        self.pos=[0,0]
        self.obs=[0,0]
    def writerow(self,row):
        for j,file in enumerate(('daimon','iori')):
            if row[1]%6==0 or row[5].startswith('gap_') or row[6].startswith('gap_'):
                with (self.path/f'r{self.n:02}'/(file+'.jsonl')).open('rb') as handle:
                    handle.seek(self.pos[j])
                    for line in handle:
                        z=json.loads(line)
                        self.cnt[j]+=int(z['event']=='choose')
                        self.obs[j]=z.get('seen',self.obs[j])
                    self.pos[j]=handle.tell()
        super().writerow(row)
    def text(self,s,x,y,size=20,ink=base.CREAM,right=False):
        if y==9 and x==20:s='大門五郎   /   專屬打法     vs     八神庵   /   破僵局 v5'
        elif y==471:s='八神   /   防摔與立回'
        elif y==601:s=f'{self.cnt[0]}   /   {self.cnt[1]}' if right else '破局選招　大門 / 八神'
        elif y==716 and not self.end:s=f'{self.obs[0]}   /   {self.obs[1]}' if right else '貝氏觀測　大門 / 八神'
        else:return super().text(s,x,y,size,ink,right)
        return base.Show.text(self,s,x,y,size,ink,right)

if __name__=='__main__':
    mode,name=sys.argv[1:3]
    assert mode in ('show','replay','fork','onlyD','onlyI')
    dest=ROOT/name
    assert dest.parent==ROOT and not dest.exists()
    match.Live=P1
    P1.start=8502 if mode=='onlyI' else 1787 if mode in ('fork','onlyD') else 1
    P2.start=8502 if mode=='onlyD' else 1787 if mode in ('fork','onlyI') else 1
    base.freeze=freeze
    base.duel=paired_duel
    base.WallPlayer=P2
    base.WallScreen=View
    messages()
    if mode!='show':base.live=check
    else:
        first=140
        for p in V4.glob('*/*.state'):
            if p.stem.isdigit():assert int(p.stem) not in range(first,first+10)
    base.main(dest,'show',140)
