"""AES TEAM PLAY. Three P1 controllers, one native Level 8 CPU team."""
import argparse,csv,datetime,json,os,struct,subprocess,sys
from contextlib import ExitStack
from pathlib import Path
HOME=Path(__file__).resolve().parent
sys.path.insert(0,str(HOME.parent/'chizuru/v03'))
from single_live import (Audio,Display,MANIFEST,Match,MODEL,ROOT,menu,enable,load,pick,
                         panel,torch,cv2,np,History,pg,digest)
from cover_driver import GuardDriver,attach_cover
from cover import LABELS
from lab import hp
from after_guard import AfterGuard
from height_guard import HeightGuard, LABEL as HEIGHT_LABEL

KEYS='ua_rrrrrddda_ua_dddda_a__a__a_ddda_uuura_rrrda_______a_a_a'
INTRO=1099
ORDER=(27,2,15)
ROLE={27:'iori',2:'daimon',15:'chizuru'}
NAME={27:'八神庵',2:'大門五郎',15:'神樂千鶴'}
SEED=981599
panel.LABELS.update(LABELS)


class Worker:
    def __init__(self,dest,who):
        self.who=who
        self.log=dest/(ROLE[who]+'.log')
        env=os.environ.copy()
        env.pop('PYTHONPATH',None)
        env['PYTHONUTF8']='1'
        with self.log.open('xb') as err:
            self.p=subprocess.Popen([sys.executable,'-B','-u',str(HOME/'controller.py'),str(who),str(dest)],
                stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,cwd=HOME,env=env,creationflags=subprocess.CREATE_NO_WINDOW)
    def read(self,k):
        data=self.p.stdout.read(k)
        if len(data)!=k:
            raise RuntimeError(self.log.read_text(encoding='utf8',errors='replace')[-1300:])
        return data
    def key(self,m,reset,override=None):
        v=m.c.video_frame() if self.who==27 and not reset else None
        dims=(v.width,v.height,v.pitch) if v else (0,0,0)
        self.p.stdin.write(struct.pack('<5H',reset,*dims,65535 if override is None else override))
        self.p.stdin.write(bytes(m.r))
        if v:self.p.stdin.write(bytes(v.data)[:v.pitch*v.height])
        self.p.stdin.flush()
        pad,name=struct.unpack('<H94s',self.read(96))
        return pad,name.rstrip(b'\x00').decode('utf8','ignore')
    def close(self):
        self.p.stdin.close()
        try:self.p.wait(timeout=12)
        except subprocess.TimeoutExpired:
            self.p.kill()
            self.p.wait()
            raise
        self.p.stdout.close()
        if self.p.returncode:print('worker ended',self.log,self.p.returncode,flush=True)


class Team:
    def __init__(self,dest,stack):
        self.workers={}
        for who in (27,2):
            w=self.workers[who]=Worker(dest,who)
            stack.callback(w.close)
        self.net,self.book=load(MODEL)
        enable(self.book)
        attach_cover(self.book)
        self.choices=stack.enter_context((dest/'chizuru.jsonl').open('x',encoding='utf8'))
        self.heights=stack.enter_context((dest/'chizuru_height.jsonl').open('x',encoding='utf8',buffering=1))
        self.replies=stack.enter_context((dest/'after_guard.jsonl').open('x',encoding='utf8',buffering=1))
        for w in self.workers.values():
            if w.read(5)!=b'READY':raise RuntimeError(w.log)
    def enter(self,m,n):
        self.who=m.r[0x8170]
        self.round=n
        self.reset=True
        self.reply=AfterGuard(self.who)
        self.frame=0
        if getattr(self,'adapt',None):self.adapt.enter(n)
        if self.who==15:
            self.height=HeightGuard()
            self.c=GuardDriver(m,self.book)
            self.rng=np.random.default_rng(SEED+n)
    def step(self,m):
        if self.who!=m.r[0x8170]:raise RuntimeError('Unexpected active fighter change')
        self.frame+=1
        a=self.reply
        force=a.next(m,self.frame)
        if a.hold and a.hold['send']==self.frame:
            self.log_reply('cover',a.hold)
        first=a.active is not None and a.active['send']==self.frame
        if first or a.outcome:
            self.log_reply('send' if first else 'result',a.active if first else a.outcome)
        if a.events and a.events[-1]['block']==self.frame-1:self.log_reply('block',a.events[-1])
        label=a.label
        if getattr(self,'adapt',None):
            busy=False
            if self.who==15:
                d=self.c
                busy=bool(d.follow or d.chain or d.ten_game or d.wake or d.cover_due or d.cover
                          or d.forced or d.current and d.current.name not in ('block_low','block_high','walk','dash'))
            decision=self.adapt.next(m,self.frame,locked=force is not None or bool(a.block or a.active or a.hold),busy=busy)
            if decision is not None:
                force,label=decision,self.adapt.label
                if self.who==15 and self.adapt.move.tick==1:self.c.arm('')
        if self.who!=15:
            k,tag=self.workers[self.who].key(m,self.round if self.reset else 0,force)
            self.reset=False
            if force is not None:
                k,tag=force,label
            m.step(k)
        else:
            d=self.c
            d.events.clear()
            if first:d.arm('')
            k=d.poll() if force is None else force
            if force is not None:
                d.name=label
                d.last_choice=d.frames
            motion=d.current is not None and d.current.name not in ('block_low','block_high')
            locked=force is not None or motion or bool(d.follow or d.chain)
            if k is None:
                # This is a fresh decision, not an ongoing motion. Check an
                # incoming overhead before sampling a new poke or updating
                # option memory. Never log a fictitious PPO choice.
                probe=96 if m.face() else 160
                safe=self.height.adjust(m.r,probe,locked=locked or d.forced is not None
                                        or bool(d.cover_due or d.wake or d.ten_game))
                if self.height.event:
                    k=safe
                    self.height.event.update(raw=None,source='before_pick')
                else:
                    k,_,info=pick(d,self.net,self.rng)
                    print(json.dumps(dict(round=self.round,f=d.frames+1,**info)),file=self.choices)
            else:
                k=self.height.adjust(m.r,k,locked=locked)
            self.height.log(self.heights,self.round,self.frame)
            d.tick(k)
            tag=HEIGHT_LABEL if self.height.event else d.name
            if d.cover_log and d.cover_log[-1]['f']==d.frames:
                print(json.dumps(dict(round=self.round,update=d.cover_log[-1])),file=self.choices)
        if a.active and not all(m.sample()[:2]):
            a.next(m,self.frame+1)
            if a.outcome:self.log_reply('result',a.outcome)
        return k,tag

    def log_reply(self,event,data):
        print(json.dumps(dict(round=self.round,who=self.who,f=self.frame,event=event,**data),
                         ensure_ascii=False),file=self.replies)


def ready(m):
    r=m.r
    # AES Team Play: on the last pre-fight frame the subclock is still 70.
    # This pulse precedes the first CPU step on all ten recorded openings.
    # If the pulse is absent, take over as soon as the subclock ticks.
    sub=r[0xa83a]
    start=(sub==70 and r[0x85d0]==1) or 0<sub<70
    return (r[0xa83b]==96 and start and r[0x8170] in ORDER
        and r[0x8271]==0 and r[0x8471]==129 and r[0x8238]<=103 and r[0x8438]<=103)


def save(file,data):
    file.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')


def trial(m,team,dest):
    # Controller interface tests only. Let the CPU advance the roster by idling P1.
    pads=menu(KEYS)
    played=[]
    for i in range(22000):
        if i>len(pads)+180 and ready(m):
            who=m.r[0x8170]
            assert who==ORDER[len(played)]
            team.enter(m,len(played)+1)
            played.append(who)
            commands=[]
            for j in range(160):
                if j==80 and who!=15:
                    team.enter(m,10+len(played))
                k,tag=team.step(m)
                commands.append(k)
                assert m.r[0x8170]==who and all(m.sample()[:2])
            print('TEST',who,i,m.sample()[:5],len(set(commands)),tag,flush=True)
            if len(played)==3:
                print('HANDOFF OK',played)
                return
        else:
            m.step(pads[i] if i<len(pads) else 0)
    raise RuntimeError('incomplete controller smoke test')


def run(mode, runs_dir=HOME/'runs'):
    torch.set_num_threads(1)
    cv2.setNumThreads(1)
    dest=runs_dir.resolve()/datetime.datetime.now().strftime(mode+'-%Y%m%d-%H%M%S-%f')
    dest.mkdir(parents=True)
    print('OUTPUT',dest,flush=True)
    with ExitStack() as stack:
        team=Team(dest,stack)
        m=stack.enter_context(Match(True))
        m.side,m.me,m.them=0,0x8100,0x8300
        audio=Audio(json.loads(MANIFEST.read_bytes())['core']['path']) if mode=='live' else None
        for _ in range(INTRO):m.step(0)
        if mode=='probe':
            return trial(m,team,dest)
        from broadcast import run_game
        run_game(dest,m,team,audio)
    if mode=='live':
        from recap import recap
        recap(dest)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['probe','live'])
    p.add_argument('--runs-dir',type=Path,default=HOME/'runs')
    args=p.parse_args()
    run(args.mode,args.runs_dir)
