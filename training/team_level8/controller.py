"""Separate Python interpreters for the two legacy import trees, no emulator here."""
from pathlib import Path
from types import SimpleNamespace
import collections, json, os, random, struct, sys
from contextlib import redirect_stdout
from dataclasses import replace
from height_guard import HeightGuard, LABEL as HEIGHT_LABEL
root=Path(__file__).resolve().parents[2]
lab=Path('F:/Source/KOF98-Vision-Lab')
for var in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):
    os.environ[var]='1'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT']='1'


class Iori:
    def __init__(self,path):
        from iori_defense import IoriDefense, LABELS
        self.defense_class,self.names=IoriDefense,LABELS
        self.safety_log=(path/'iori_defense.jsonl').open('x',encoding='utf8',buffering=1)
        self.heights=(path/'iori_height.jsonl').open('x',encoding='utf8',buffering=1)
        self.path=path
        sys.path.insert(0,str(root/'experiments/daimon_meter_cross/ppo10_v1/v1_5/special'))
        if sys.version_info[:2]==(3,10):
            sys.path.append(str(Path.home()/'AppData/Local/Programs/Python/Python310/Lib/site-packages'))
        from iori_adapter import NativeIori
        self.native=NativeIori
        self.p=None
        self.new(1)

    def new(self,n):
        self.p=self.native(self.path/f'iori-{n:02}',981599+n,root,lab)
        # The generator builds observations when resumed. Use the button actually
        # sent by the referee on the previous tick, even during a guard override.
        self.applied=None
        scope=self.p.player.__globals__
        relative=scope['relative']
        scope['relative']=lambda pad,p,q: relative(pad if self.applied is None else self.applied,p,q)

    def reset(self,round_id):
        self.height=HeightGuard()
        self.defense=self.defense_class()
        self.round_id=round_id
        if self.p is not None and self.p.bot is not None:
            self.p.session.finish(self.frame)
            self.p.close()
            self.new(round_id)
        self.frame=0
        self.p.seed=981599+round_id
        file=self.p.directory/'policy.json'
        z=json.loads(file.read_bytes())
        z.update(p1='Iori AI',p2='Level 8 CPU',seed=self.p.seed,seat=0)
        file.write_text(json.dumps(z,indent=2),encoding='utf8')

    def key(self,r,pic,override=None):
        assert r[0x8170]==27
        p=self.p
        rt=p.runtime
        self.frame+=1
        # Native arcade player, P1 seat. Neither image nor player blocks are mirrored.
        with p.inference_mode():
            raw=p.fighters(r)
            state=[replace(x,hp=p.arc.health(x.hp,r[0xa946+256*i],r[0xd946+256*i]))
                   for i,x in enumerate(raw)]
            rt.reading=rt.evaluator.update(self.frame-1,p.State(state[0].hp,state[1].hp,
                r[0x82e2]+min(1,r[0x81e9]/128),r[0x84e2]+min(1,r[0x83e9]/128),
                state[0].x,state[1].x,10*(r[0xa83b]>>4)+(r[0xa83b]&15)))
            rt.apply_mode(rt.reading.mode)
            rt.note=''
            if self.frame==1:
                p.bot=p.player(raw,p.seed,p.models,p.arc.ConfirmedPunishRoutes,0,bytearray(r))
                button=next(p.bot)
            else:
                button=p.bot.send((raw,state,bytearray(r),pic))
            pad,tag=self.defense.next(r,int(button),override)
            pad=self.height.adjust(r,pad,locked=override is not None or bool(tag or rt.note))
            if self.height.event:
                self.height.log(self.heights,self.round_id,self.frame)
                self.defense.inputs[-1]=pad
            self.applied=pad
            if tag:
                print(json.dumps(dict(round=self.round_id,f=self.frame,tag=tag,pad=pad,
                      raw=int(button),start=self.defense.started)),file=self.safety_log)
            return pad,HEIGHT_LABEL if self.height.event else self.names.get(tag) or rt.note or str(rt.reading.mode)
    def close(self):
        self.heights.close()
        self.safety_log.close()
        if self.p.bot:self.p.session.finish(self.frame)
        self.p.close()


class Daimon:
    def __init__(self,path):
        sys.path.insert(0,str(root/'training/winrate_review'))
        from play import setup_daimon,ENV
        setup_daimon()
        os.chdir(ENV)
        from neutral_game import Neutral
        from nash_live import Belief
        from live21 import Live
        from policy12 import load_new
        from anti import fighters
        from chain import Arena,face,orient
        from chain_policy import ChainPolicy,t
        import chain
        self.net=ChainPolicy()
        self.net.load_state_dict(t.load(chain.out/'neutral_60.pt',map_location='cpu',weights_only=True)['model'])
        self.net.eval()
        self.neutral=load_new()
        self.Arena,self.Live,self.Belief,self.Neutral=Arena,Live,Belief,Neutral
        self.fighters,self.face,self.orient=fighters,face,orient
        self.eval=t.inference_mode
        self.log=(path/'daimon.jsonl').open('x',encoding='utf8')
        self.heights=(path/'daimon_height.jsonl').open('x',encoding='utf8',buffering=1)
    def reset(self,n):
        self.height=HeightGuard()
        self.n=n
        self.env=self.Arena(None)
        self.rng=random.Random(9823+n)
        self.game=self.Neutral()
        self.bot=None
        self.frame=0
    def key(self,r,pic,override=None):
        assert r[0x8170]==2
        e=self.env
        # Only the private observation is reordered. Live21 expects Daimon in block two.
        e.r=bytearray(r)
        e.r[0x8100:0x8500]=r[0x8300:0x8500]+r[0x8100:0x8300]
        e.p,e.d=self.fighters(e.r)
        if self.bot is None:
            e.hist=collections.deque([e.frame(0)]*40,maxlen=40)
            e.prev=False
            e.block=e.tries=e.capture=e.damage=e.taken=e.hit=e.chip=e.f=e.delay=0
            e.enemy='guard'
            self.bot=self.Live(self.net,9823+self.n,self.Belief(36 if e.p.character==36 else 0))
        else:
            e.hist.append(e.frame(self.previous))
        self.frame+=1
        s=self.face(e.p,e.d)
        b=self.bot
        idx=len(b.events)
        with self.eval():
            self.game.observe(e,b.events)
            key=int(b.pad(e,lambda:self.game.choose(self.neutral,e,self.rng,b.events)) or 0)
        name=str(b.action)
        # A diagonal in a buffered throw or roll must stay intact.
        defending=('guard' in name or 'block' in name or
                   name in ('boss_low','low','defend','leona_brake','v20_cover','v20_brake'))
        key=self.height.adjust(r,key,locked=override is not None or not defending)
        self.height.log(self.heights,self.n,self.frame)
        self.previous=self.orient(key if override is None else override,s)
        if len(b.events)>idx:
            print(json.dumps([self.n,self.frame,b.events[idx:]],default=str),file=self.log)
        return key,HEIGHT_LABEL if self.height.event else name
    def close(self):
        self.heights.close()
        self.log.close()


def read_packet(stream,size,allow_eof=False):
    # A Windows pipe can return less than requested even in blocking mode.
    data=stream.read(size)
    if len(data)==size or (not data and allow_eof):return data
    buf=bytearray(data)
    while len(buf)<size:
        part=stream.read(size-len(buf))
        if not part:raise EOFError(f'truncated input: {len(buf)} of {size}')
        buf.extend(part)
    return bytes(buf)


def loop():
    source=sys.stdin.buffer
    reply=sys.stdout.buffer
    sys.stdout=sys.stderr
    who=int(sys.argv[1])
    path=Path(sys.argv[2])
    player={2:Daimon,27:Iori}[who](path)
    reply.write(b'READY');reply.flush()
    try:
        while True:
            header=read_packet(source,10,allow_eof=True)
            if not header:break
            reset,w,h,stride,override=struct.unpack('<5H',header)
            if reset:player.reset(reset)
            ram=read_packet(source,65536)
            pic=SimpleNamespace(data=read_packet(source,h*stride),width=w,height=h,pitch=stride) if w else None
            button,label=player.key(ram,pic,None if override==65535 else override)
            reply.write(struct.pack('<H94s',button,str(label).encode()[:94]));reply.flush()
    finally:
        player.close()


if __name__=='__main__':loop()
