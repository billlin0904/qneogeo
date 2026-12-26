from neutral_game import lookup
def duel_setup(c,r,side,lag,cpu,ex):
    c.load(Path(__file__).resolve().parent.parent/f'pool/{side}-{lag}.state')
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
from neutral_game import Neutral,root as neutral_root
from nash_live import Belief
from omega_live import Live
from pathlib import Path
import nash_live, arsenal
assert nash_live.String is arsenal.String and Path(arsenal.__file__).parent == Path(__file__).parent
from policy12 import load_new
from quake_timing import TIMES
from meter_hud import HUD,prob
from anti import *
from chain import *
from chain_policy import ChainPolicy,t
from probe import CONF,FbneoClient
import fbneo_bootstrap as boot
sys.path.insert(0,str(out.parents[1]/'live_kyo'))
from play_live_lex import human_pad,picture,controller,pg
from live_runtime import AudioCapture,native
from aes_hp import read_life
import csv,json,time,datetime
@t.inference_mode()
def main(tmp):
    t.set_num_threads(2)
    net=ChainPolicy()
    net.load_state_dict(t.load(out/'neutral_60.pt',map_location='cpu',weights_only=True)['model'])
    net.eval()
    neutral=load_new()
    with FbneoClient(Path('C:/Users/User/.codex/visualizations/2026/09/06/01a07860-680d-7903-8eb1-a74dfb1cd293/daimon_wake_cpu/mid_oki/clark_cross/aes_run').parent/'aes_menu/home.dll',CONF['core']['path'],CONF['rom']['path'],CONF['system_dir'],tmp,capture_video=True) as c:
        native(c)
        import hashlib
        home=Path(__file__).parent;home.mkdir(parents=True,exist_ok=True)
        assert CONF['difficulty']==8 and CONF['mode']=='single one-point'
        for key in ('core','rom','runtime','level8_menu_evidence'):
            assert hashlib.sha256(Path(CONF[key]['path']).read_bytes()).hexdigest()==CONF[key]['sha256']

        r=memory(c)
        env=Arena(c)
        ram=bytearray(65536)
        def sync():
            ram[:]=bytes(r)
            ram[0x8100:0x8500]=ram[0x8300:0x8500]+ram[0x8100:0x8300]
            env.p,env.d=fighters(ram);env.r=ram
        def init():
            sync()
            env.hist=collections.deque([env.frame(0)]*40,maxlen=40)
            env.prev=False;env.block=env.tries=env.capture=env.damage=env.taken=env.hit=env.chip=env.f=0
            env.delay=0;env.enemy='guard'
        def decide():
            return game.choose(neutral,env,rng,bot.events)
        import wave,subprocess,shutil
        record=lookup()['specific']['11-0']
        dest=neutral_root/datetime.datetime.now().strftime('clark-probe-%Y%m%d-%H%M%S')
        dest.mkdir()
        print(dest,flush=True)
        openings=[]
        for lag in range(100,110):
            duel_setup(c,r,0,lag,11,0)
            path=dest/f'{lag}.state'
            c.save(path)
            openings.append(path)
        cam=AudioCapture()
        pg.display.init();pg.font.init()
        samples=0
        pg.mixer.init(cam.rate,-16,2,512)
        channel=pg.mixer.Channel(0)
        screen=pg.display.set_mode((1326,776))
        pg.display.set_caption('KOF 98   /   DAIMON AI   +   LEVEL 8 CLARK   /   10 ROUNDS')
        font=pg.font.Font('C:/Windows/Fonts/msjhbd.ttc',23)
        hud=HUD();hud.reset()

        score=[0,0,0];results=[];stage=f=F=games=0;points=[0,0];new=True;last_end=0;hp=[104,104];supers=0;cpu=-1
        phase='ready';bot=None;note='準備開始一鏡到底      /      兩勝制'
        def draw():
            screen.fill((14,16,20))
            if c._video is not None:screen.blit(pg.transform.scale(picture(c.video_frame())[0],(960,672)),(0,52))
            for yy,txt in [(8,f'大門五郎   /   AI      vs      LV 8 克拉克     •     第 {games} / 10 局      |      {score[1]} : {score[0]}'),(734,note)]:
                screen.blit(font.render(txt,True,(255,218,122)),(20,yy))
            g=env.hist[-1][3] if bot else 0
            hud.sample_frame(stage,f,'最終關' if cpu==36 else 'AI 對戰',g)
            hud.winrate_header(screen,960,hud,games,phase,score,10)
            pg.draw.rect(screen,(27,26,23),(960,198,366,578))
            def label(txt,y,gold=False):
                screen.blit(font.render(txt,True,(255,213,112) if gold else (244,243,235)),(981,y))
            label('大門  /  克拉克專屬 11-0',215,True)
            act=bot.action if bot else '等待開始'
            label(dict(clark_D4='前跳第 4 幀 D',clark_probe_hold='落地保持距離',clark_wall_head='版邊頭上揮擊',storm='嵐之山・根拔',storm2='續・切株返',storm3='根拔裏投',storm3max='MAX 續・天地返',boss_low='蹲防',boss_high='站防',boss_counter='天地返反擊',ppo_2a='下 A',ppo_far_d='遠站 D',ppo_head='頭上揮擊',ppo_jump_d='前跳 D',ppo_fake='假地雷震',tenchi='天地返').get(act,act)[:23],255)
            label('大門 HP           對手 HP    /104',316,True)
            label(f'{hp[1]:03}                    {hp[0]:03}',355)
            label(f'持氣   {int(r[0x82e2]) if bot else 0} 顆       大絕命中   {supers}',409)
            label('起身博弈    /    NASH',478,True)
            if bot:
                z=bot.stock.b
                label(('有氣' if len(z.pi)>4 else '無氣')+f'   λ {z.lam:.1%}   觀測 {z.total}',522)
                names=['定時天地返','頭上揮擊','下 A 接天地返','防守','地獄極樂落','下 A 接極樂落','近 C 接極樂落','嵐之山']
                for j,k in enumerate(z.pi.argsort()[::-1][:3]):
                    if z.pi[k]>.0001:label(f'{names[k]}    {z.pi[k]:.1%}',566+j*40)
                nb=game.bands[game.k]
                label(f'中立 {("近","中","遠")[game.k]} {game.tag}  λ {nb.lam:.1%}  N {nb.total}',680)
            label(f'F {F:06}     /     回合勝 {score[1]}',714,True)
            pg.display.flip()
        enc=shutil.which('ffmpeg')
        def ff(args):return subprocess.Popen([enc,'-loglevel','error',*args],stdin=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)
        vid=ff(['-f','rawvideo','-s','1326x776','-pix_fmt','rgb24','-r','60','-i','pipe:0','-c:v','libx264','-preset','veryfast','-crf','19','-pix_fmt','yuv420p',str(dest/'screen.mkv')])
        wav=wave.open(str(dest/'game.wav'),'wb');wav.setparams((2,2,cam.rate,0,'NONE',''))
        log=open(dest/'frames.csv','x',newline='')
        wr=csv.writer(log);wr.writerow('video_frame round frame daimon_pad cpu_external_pad action daimon_hp clark_hp daimon_act clark_act distance meter events band form far_observations far_lambda'.split())
        buf=bytearray()
        try:
            for games,path in enumerate(openings,1):
                stage=games
                c.load(path)
                native(c)
                init()
                assert (env.d.character,env.p.character,r[0x8471])==(2,11,129)
                game=Neutral();cpu=11;f=0;phase='play';hud.reset()
                seed=9823+games
                rng=random.Random(seed);bot=Live(net,seed,Belief(0))
                clock=time.perf_counter()
                calls=0
                print('START',games,flush=True)
                while True:
                    if any(e.type==pg.QUIT or e.type==pg.KEYDOWN and e.key==pg.K_ESCAPE for e in pg.event.get()):return
                    assert r[0x8471]==129
                    s=face(env.p,env.d);prior=env.d.animation;idx=len(bot.events)
                    game.observe(env,bot.events);x=bot.pad(env,decide);x=0 if x is None else x;events=bot.events[idx:]
                    if 'far14:11-0' in events:
                        assert game.bands[2].m.tolist()==record['matrix']
                        calls+=1
                    y=0
                    cam.sound.clear();c.step(x,y);F+=1
                    samples+=len(cam.sound)//4
                    wav.writeframesraw(cam.sound);buf.extend(cam.sound)
                    if len(buf)>=9600 and channel.get_queue() is None:
                        sound=pg.mixer.Sound(buffer=bytes(buf));buf.clear()
                        if channel.get_busy():channel.queue(sound)
                        else:channel.play(sound)
                    sync();f+=1;env.hist.append(env.frame(orient(x,s)))
                    hp=read_life(r)
                    if env.d.animation in (156,169,178) and 400<=env.p.animation<500 and env.d.animation!=prior:supers+=1
                    hud.push(f,hp)
                    note=f'錄影中     /     第 {games} 場     •     F{f}      /      早 D {bot.events.count("clark_jd_D4")}    下 A {bot.events.count("clark_probe_2a")}    版邊頭上 {bot.events.count("clark_wall_head")}'
                    done=min(hp)==0 or r[0xa83a]==r[0xa83b]==0
                    if done:
                        win=hp[1]>hp[0]
                        phase='finish'
                        score[1 if win else 0 if hp[0]>hp[1] else 2]+=1
                        hud.last_result=dict(winner='Iori' if win else 'Kyo' if hp[0]>hp[1] else 'Draw',frames=f,round=games)
                        results.append(dict(game=games,daimon_seed=seed,frames=f,daimon=hp[1],clark=hp[0],special_calls=calls,observed=game.bands[2].total))
                        (dest/'results.json').write_text(json.dumps(results))
                        print(results[-1],flush=True)
                        note='大門勝' if win else '克拉克勝' if hp[0]>hp[1] else '平手'
                    wr.writerow([F,games,f,x,y,bot.action,*hp[::-1],env.d.animation,env.p.animation,env.hist[-1][3],r[0x82e2],events,game.k,game.form,game.bands[2].total,game.bands[2].lam])
                    draw();vid.stdin.write(pg.image.tobytes(screen,'RGB'))
                    if f==300:pg.image.save(screen,str(dest/f'game{games}.png'))
                    if F%60==0:log.flush()
                    clock+=len(cam.sound)/(4*cam.rate) if cam.sound else 1/60
                    now=time.perf_counter()
                    if clock>now:time.sleep(clock-now)
                    elif now-clock>.1:clock=now
                    if done:
                        log.flush()
                        break
        finally:
            log.close();wav.close();vid.stdin.close();vid.wait()
            if F:
                pg.image.save(screen,str(dest/'last.png'))
                ratio=samples/cam.rate*60/F if samples else 1
                assert ff(['-itsscale',str(ratio),'-i',str(dest/'screen.mkv'),'-i',str(dest/'game.wav'),'-c:v','copy','-c:a','aac','-b:a','192k','-movflags','+faststart',str(dest/'Daimon-vs-Clark-L8.mp4')]).wait()==0
                print('SAVED', F, flush=True)
        pg.time.wait(1500)
        pg.quit()
with TemporaryDirectory() as tmp:main(tmp)








