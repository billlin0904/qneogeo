"""CPU Clark regression, old observed inputs to fork, then live v1.7. No matrix fitting."""
import sys
from pathlib import Path
if len(sys.argv)==1:sys.argv.append('new')
ARM17=Path(__file__).resolve().parent
exec((ARM17/'headless.py').read_text(encoding='utf8'))
def run(c,r,net,neutral):
    src=ARM17.parent/'v16_1'/'clark-probe-20261226-183626'
    with (src/'frames.csv').open() as source:data=list(csv.DictReader(source))
    with (ARM17/'results'/'clark.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow('game fork verified start_hp start_enemy start_stock jump_d hit_d hit_jab jab_gap hit_head catch super_damage hp enemy end'.split())
        for i,start in ((3,1174),(5,1906)):
            c.load(src/f'{99+i}.state')
            env=Arena(c)
            ram=bytearray(65536)
            def sync():
                ram[:]=bytes(r)
                ram[0x8100:0x8500]=ram[0x8300:0x8500]+ram[0x8100:0x8300]
                env.p,env.d=fighters(ram);env.r=ram
            sync()
            env.hist=collections.deque([env.frame(0)]*40,maxlen=40)
            env.prev=False;env.block=env.tries=env.capture=env.damage=env.taken=env.hit=env.chip=env.f=0
            env.delay=0;env.enemy='guard'
            def tick(x):
                s=face(env.p,env.d)
                c.step(x,0);sync()
                env.hist.append(env.frame(orient(x,s)))
                return read_life(ram)
            seen=0
            for z in data:
                if int(z['round'])!=i:continue
                if int(z['frame'])==start:break
                h,k=tick(int(z['daimon_pad']))
                _,d,p,g,*_=env.hist[-1]
                assert (h,k,d,p,g)==tuple(int(z[name]) for name in 'daimon_hp clark_hp daimon_act clark_act distance'.split())
                seen+=1
            assert seen==start-1
            before=h,k,ram[0x84e2]
            game=Neutral();seed=9823+i
            rng=random.Random(seed);bot=Live(net,seed,Belief(0))
            def decide():return game.choose(neutral,env,rng,bot.events)
            jd=hd=ha=gap=head=catch=post=0
            for frame in range(start,start+350):
                game.observe(env,bot.events);x=bot.pad(env,decide) or 0
                if x&512 and not jd:jd=frame
                prev=k
                h,k=tick(x)
                _,d,p,g,*_=env.hist[-1]
                if d==156 and 400<=p<500 and not catch:catch=frame
                if k<prev:
                    if d==123:hd=frame
                    if d==80:ha=frame;gap=g
                    if d==209:head=frame
                    if catch:post+=prev-k
                if not min(h,k) or (catch and p<400 and post):break
            row=[i,start,seen,*before,jd,hd,ha,gap,head,catch,post,h,k,frame]
            print('fork',row,flush=True);w.writerow(row)
with TemporaryDirectory() as tmp:main(tmp)


