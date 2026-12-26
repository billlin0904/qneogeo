from pathlib import Path
BASE11=Path(__file__).resolve().parent
src=(ARM17/'arcade.py').read_text(encoding='utf8')
src=src.replace('neutral=load_new()',"neutral=None if sys.argv[1]=='collect' else load_new()")
exec(src.replace('capture_video=True','capture_video=False')[:src.index('        env=Arena')+1].replace('== Path(__file__).parent','== ARM17').replace('t.set_num_threads(2)','t.set_num_threads(1)')+'        run(c,r,net,neutral)\n')
import sys,os,gzip,hashlib,os,shutil,traceback
B=BASE11
roster=[(i,0) for i in range(38)]+[(i,1) for i in [0,3,4,5,6,7,8,16,21,22,23,26,36]]
def setup(c,r,side,lag,cpu,ex):
    c.load(B.parent/f'pool/{side}-{lag}.state')
    for j in (0xa84e,0xa84f,0xa851):r[j]=cpu if side else 2
    for j in (0xa85e,0xa860,0xa861):r[j]=2 if side else cpu
    r[0xa85b],r[0xa86a]=(ex,0) if side else (0,ex)
    for i in range(1350):
        c.step(0,0)
        if r[0xa83b]==96 and 0<r[0xa83a]<70:break
    else: raise RuntimeError('intro')
    a,d=fighters(r)[::1 if side else -1]
    check=(a.character,d.character,r[0x8471-side*512],r[0x8271+side*512],r[0x84d7-side*512],r[0x82d7+side*512],a.hp,d.hp,d.x<a.x)
    assert check==(cpu,2,129-side,side,ex,0,103,103,not side),check
def fight(c,r,net,neutral,side,seed,samples=None):
    env=Arena(c)
    ram=bytearray(65536)
    def sync():
        ram[:]=bytes(r)
        if not side:ram[0x8100:0x8500]=ram[0x8300:0x8500]+ram[0x8100:0x8300]
        env.p,env.d=fighters(ram);env.r=ram
    sync()
    env.hist=collections.deque([env.frame(0)]*40,maxlen=40)
    env.prev=False;env.block=env.tries=env.capture=env.damage=env.taken=env.hit=env.chip=env.f=0
    env.delay=0;env.enemy='guard'
    game=Neutral();game.samples=samples;game.pending=None
    rng=random.Random(seed);bot=Live(net,seed,Belief(36 if env.p.character==36 else 0))
    def decide():return game.choose(neutral,env,rng,bot.events)
    rows=[]
    for f in range(1,8501):
        s=face(env.p,env.d);idx=len(bot.events)
        game.observe(env,bot.events);x=bot.pad(env,decide)
        if x is None:x=0;bot.events.append("no_mask_release")
        c.step(0,x) if side else c.step(x,0)
        sync();env.hist.append(env.frame(orient(x,s)))
        h,p=read_life(ram)
        assert [h,p]==read_life(r)[::1 if side else -1]
        rows.append((f,x,bot.action,h,p,env.d.animation,env.p.animation,env.d.x,env.p.x,env.hist[-1][4],ram[0x84e2],ram[0x82e2],r[0xa83b],str(bot.events[idx:]) if idx<len(bot.events) else ''))
        if min(p,h)==0 or r[0xa83a]==r[0xa83b]==0:return rows
    raise RuntimeError('no result')

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()

