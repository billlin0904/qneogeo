from pathlib import Path
import csv,sys,collections,itertools,json
HERE=Path(__file__).resolve().parent
REPLAY_DIR=HERE.parent/'v16'/'clark-probe-20261226-174548'
LAB_DIR=HERE/'clark_lab'
LAB_DIR.mkdir(exist_ok=True)
replays=collections.defaultdict(list)
for z in csv.DictReader((REPLAY_DIR/'frames.csv').open()):
    replays[int(z['round'])].append(z)
src=(HERE/'clark10.py').read_text(encoding='utf8')
exec(src[:src.index('        import wave')].replace('capture_video=True','capture_video=False')+'        run(c,r,env,init,sync,net,neutral)\n')
from roll import command,orient,face
def snap(i,f):return LAB_DIR/f'r{i}-{f}.state'
def restore(c,r):
    targets={1:[675,684,706],3:[1437,1472,1477],5:[1003,1025,1458,1493,1502],10:[161,183,478,487,509,845,853,876,1648]}
    total=0
    for i,g in replays.items():
        c.load(REPLAY_DIR/f'{99+i}.state')
        for j,z in enumerate(g,1):
            if j in targets.get(i,[]):c.save(snap(i,j))
            c.step(int(z['daimon_pad']),0)
            d,p=fighters(r)
            got=(*read_life(r)[::-1],d.animation,p.animation,abs(d.x-p.x))
            exp=tuple(int(z[k]) for k in 'daimon_hp clark_hp daimon_act clark_act distance'.split())
            assert got==exp,(i,j,got,exp)
            total+=1
    print('matched',total,flush=True)
def run(c,r,env,init,sync,net,neutral):
    task=sys.argv[1]
    if task=='restore':
        print('CMD',command('hell','C',1),command('tenchi','C',1))
        restore(c,r)
        return
    globals()[task](c,r,env,init,sync,net,neutral)

def simulate(c,r,seq,steps=78,show=False):
    d,p=fighters(r);s=face(p,d);h,k=read_life(r)[::-1];h0,k0=h,k
    hit=[];seen=[];grab=0;trace=[]
    for t in range(steps):
        key=orient(seq[t],s) if t<len(seq) else 0
        c.step(key,0);d,p=fighters(r)
        u,v=read_life(r)[::-1];g=abs(d.x-p.x)
        if v<k:hit.append((t,d.animation,g,v))
        if 400<=d.animation<500:grab=1
        if not seen or seen[-1]!=d.animation:seen.append(d.animation)
        if show:
            cur=(key,d.animation,p.animation,u,v)
            if not trace or trace[-1][1:6]!=cur:trace.append((t,*cur,g,face(p,d)))
        h,k=u,v
        if min(u,v)<=0:break
    if show:print(trace)
    return k0-k,h0-h,grab,hit,seen
def rushscan(c,r,*args):
    with (LAB_DIR/'rushscan.csv').open('w',newline='') as fd:
        w=csv.writer(fd);w.writerow('input delay dframe damage taken grab hits acts'.split())
        for key in (144,16,80):
            for lag in range(-2,15):
                for t in range(9,27,2):
                    c.load(snap(5,1458));a=[0]*(34+lag)+[key]*2+[0]*(t-2)+[512]*3
                    z=simulate(c,r,a,96)
                    w.writerow([key,lag,t,*z])
        print('rush done')
def rollscan(c,r,*args):
    with (LAB_DIR/'rollscan.csv').open('w',newline='') as fd:
        w=csv.writer(fd);w.writerow('round frame input delay damage taken grab hits acts'.split())
        for i,f in [(1,706),(10,509),(10,876),(1,675),(10,478),(10,845)]:
            for name,keys in [('neutral_d',[16,16]+[0]*10+[512]*3),('back_d',[80,80]+[0]*10+[512]*3),('jump_d',[144,144]+[0]*10+[512]*3),('jab',[33]*4),('low',[96]*50),('back',[64]*45),('outer',list(command('outer','B',1))),('head',[162]*4),('kick',[512]*3),('C',[2]*4),('tenchi',list(command('tenchi','C',1)))]:
                for lag in ([0,2,4,6,8] if f in (706,509,876) else [0]):
                    c.load(snap(i,f));w.writerow([i,f,name,lag,*simulate(c,r,[0]*lag+keys,72)])
        print('roll done')
def jabscan(c,r,*args):
    with (LAB_DIR/'jabscan.csv').open('w',newline='') as fd:
        w=csv.writer(fd);w.writerow('round frame delay damage taken grab hits acts'.split())
        for i,f in [(10,183),(5,1025)]:
            for lag in range(15):
                c.load(snap(i,f));w.writerow([i,f,lag,*simulate(c,r,[0]*lag+[162]*2+list(command('tenchi','C',1)),65)])
        print('jab done')

def linkscan(c,r,*args):
    with (LAB_DIR/'linkscan.csv').open('w',newline='') as fd:
        w=csv.writer(fd);w.writerow('start lag press jab hdelay damage taken grab hits acts'.split())
        for start,fr,stock,n in [(5,1458,1,34),(10,509,0,0),(1,706,0,0),(10,876,0,0)]:
            cmd=list(command('hell' if stock else 'tenchi','C',1))
            for lag,dkey,jab,head in (itertools.product([0,4,8],(15,17,19,21),(12,13,14,15,16),(10,11)) if start==5 else itertools.product([0],(0,),[0],(10,11))):
                c.load(snap(start,fr))
                a=([0]*(n+lag)+[144]*2+[0]*(dkey-2)+[512]*2+[0]*(10+jab) if start==5 else [])
                a+=[33]*4+[0]*(head-4)+[162]+cmd
                out=simulate(c,r,a,195 if start==5 else 85,show=(lag,dkey,jab,head)==(0,17,13,11) or start==1 and head==11)
                w.writerow([fr,lag,dkey,jab,head,*out])
        print('link done')

def verify(c,r,env,init,sync,net,neutral):
    seqs=[(3,1437),(5,1458),(1,675),(10,478),(10,845),(1,706),(10,509),(10,876),(5,1003),(10,161),(10,1648)]
    for i,start in seqs:
        c.load(REPLAY_DIR/f'{99+i}.state');init()
        game=Neutral();seed=9823+i
        rng=random.Random(seed);bot=Live(net,seed,Belief(0))
        def decide():return game.choose(neutral,env,rng,bot.events)
        def advance(x):
            s=face(env.p,env.d)
            c.step(x,0);sync();env.hist.append(env.frame(orient(x,s)))
        # Rebuild v1.6's controller memory, including its exact neutral sampling stream.
        from unittest.mock import patch
        import clark_confirm as cc
        def old_jab(e):
            _,d,p,g,y,h,k=e.hist[-1]
            return d==80 and k<e.hist[-2][-1] and abs(y)<=2
        with patch.object(cc,'intercept',lambda *_:None), patch.object(cc,'bad_spacing',lambda *_:False), patch.object(cc,'jab_hit',old_jab), patch.object(nash_live,'jump_reply',cc.original_jump_reply):
            for z in replays[i][:start-1]:
                game.observe(env,bot.events)
                x=bot.pad(env,decide) or 0
                assert x==int(z['daimon_pad']),(i,z['frame'],x,z['daimon_pad'],bot.action,z['action'])
                advance(x)
        # Compare replayed state with the original RAM at handoff, not the agent's choice.
        z=replays[i][start-2]
        assert (*read_life(r)[::-1],env.d.animation,env.p.animation,env.hist[-1][3])==tuple(int(z[k]) for k in 'daimon_hp clark_hp daimon_act clark_act distance'.split())
        capture(c,r,env,init,sync,net,neutral,bot,game,decide,i,start,310)
def capture(c,r,env,init,sync,net,neutral,bot,game,decide,i,start,limit):
    mine=read_life(r)[1];enemy=read_life(r)[0]
    file=LAB_DIR/f'branch-{i}-{start}.csv' if start>1 else LAB_DIR/f'new-{i}.csv'
    with file.open('w',newline='') as f:
        w=csv.writer(f);w.writerow('frame pad action hp enemy d p gap dy meter events'.split())
        for t in range(start,start+limit):
            s=face(env.p,env.d);idx=len(bot.events)
            game.observe(env,bot.events);key=bot.pad(env,decide) or 0
            c.step(key,0);sync();env.hist.append(env.frame(orient(key,s)))
            k,h=read_life(r)
            w.writerow([t,key,bot.action,h,k,env.d.animation,env.p.animation,*env.hist[-1][3:5],r[0x82e2],';'.join(bot.events[idx:])])
            if min(k,h)==0 or r[0xa83a]==r[0xa83b]==0:break
    print('DONE',i,start,t,h,k,flush=True)
def series(c,r,env,init,sync,net,neutral):
    for i in range(1,11):
        c.load(REPLAY_DIR/f'{99+i}.state');init()
        assert (env.d.character,env.p.character,r[0x8471])==(2,11,129)
        game=Neutral();seed=9823+i
        rng=random.Random(seed);bot=Live(net,seed,Belief(0))
        def decide():return game.choose(neutral,env,rng,bot.events)
        capture(c,r,env,init,sync,net,neutral,bot,game,decide,i,1,8500)

def contact(c,r,env,init,sync,net,neutral):
    from clark_confirm import RushJump,jump_reply
    with (LAB_DIR/'contact.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow('requested gap route stock response jab jab_hit jab_gap head_key head_hit finish-act events'.split())
        for distance in (33,40,48,55,65,72,80,94,102,111,120,130,138,146,154,163,172):
            duel_setup(c,r,0,103,11,0)
            r[0x8471]=1
            for _ in range(45):c.step(0,0)
            for _ in range(240):
                d,p=fighters(r)
                if p.x-d.x<=distance:break
                c.step(128,0)
            for _ in range(16):c.step(0,0)
            c.save(Path(tmp)/'ready.state')
            for route in ('jab','jump'):
                if (distance>80 and route=='jab') or (distance<80 and route=='jump'):continue
                for stock in (0,1):
                    for reply in ('idle','guard','retreat'):
                        c.load(Path(tmp)/'ready.state');r[0x82e2]=stock;init()
                        live=Live(net,98,Belief(0))
                        if route=='jump':live.jump_jab=RushJump(face(env.p,env.d))
                        jab=hit=head=key3=fin=0;gap=env.hist[-1][3];jabgap=-1
                        for n in range(118):
                            prev=env.hist[-1]
                            if live.jump_jab:x=jump_reply(live,env)
                            elif route=='jab' and n==0:x=live.combo('jab_tenchi',env)
                            elif live.string:
                                x=live.string.step(env)
                                if x is None:live.string=None
                            else:x=0
                            x=x or 0
                            s=face(env.p,env.d)
                            y={'idle':0,'guard':orient(96,-s),'retreat':orient(64,-s)}[reply]
                            if x&2 and x&32 and not (x&512):key3=1
                            c.step(x,y);sync();env.hist.append(env.frame(orient(x,s)))
                            _,d,p,g,dy,own,h=env.hist[-1]
                            if d in (80,81):jab=1
                            if h<prev[-1]:
                                if d in (80,81):hit=1;jabgap=g
                                if d==209:head=1
                            if d in (155,156):fin=d
                        w.writerow([distance,gap,route,stock,reply,jab,hit,jabgap,key3,head,fin,';'.join(live.events)])
    print('contact done')

with TemporaryDirectory() as tmp:main(tmp)
