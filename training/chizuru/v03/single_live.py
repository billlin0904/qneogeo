"""One AES Single Play attempt with the v0.3 driver. No state loads or retries."""
import argparse
import csv
import ctypes as ct
import datetime
import json
import os
from pathlib import Path
import subprocess as sp
import sys
import time
import wave
from functools import lru_cache

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import cv2
import numpy as np
import pygame as pg
import torch
from PIL import Image, ImageDraw

from strategy import Driver, NAMES, load, predict
from punish import PunishDriver, ConfirmC
from tenzui import TenzuiDriver, attach, CONFIG
from seal_wake import SealDriver, enable, CONFIG as SEAL_CONFIG
from lab import HOME_DLL, MANIFEST, Match, ROOT, digest, word
from challenge import MENU, SEED, menu
import panel
REVIEW = ROOT.parent / 'winrate_review'
sys.path.insert(0, str(REVIEW))
from rate_strip import History
from fight_review import report
from guard_audit import contact, blocked

MODEL = ROOT / 'runs' / 'v03'
EXTRA = {
    'direct':'下 C 接零技', 'high':'前 A', 'jab':'下 A', 'throw':'普通投',
    'jc_formation_d':'跳 C 接近 C 三籟', 'jc_half':'跳 C 接近 C 祝詞',
    'jc_low_half':'跳 C 接下 C 祝詞', 'jc_low_quick':'跳 C 接下 C 玉響',
    'jc_low_seal':'跳 C 接下 C 零技', 'jc_quick':'跳 C 接近 C 玉響',
    'jc_seal':'跳 C 接近 C 零技', 'lights':'下 B 接兩次下 A',
    'lights_seal':'下段三連接零技', 'link_2A_direct':'跳 C 接下 A 零技',
    'link_2C6A_A':'跳 C 接下 C 前 A', 'link_2C_A':'跳 C 下 C 祝詞零技',
    'link_5C_A':'跳 C 近 C 祝詞零技',
    'wake_bait':'起身騙招', 'wake_formationB_low':'三籟掩護下段',
    'wake_hopD':'起身小跳 D', 'wake_late6C':'延遲 C 投', 'wake_late6D':'延遲 D 投',
    'wake_low':'起身下段', 'wake_low_seal':'起身下段接零技',
    'wake_overhead':'起身前 A', 'wake_tick6C':'下 B 接 C 投',
}
for name in NAMES:
    if name.startswith('nor_'):
        _, key, timing, end = name.split('_')
        EXTRA[name] = ('延遲' if timing == '22' else '') + '祝詞 ' + key + (' 收手' if end == 'stop' else ' 天瑞 ' + end)
panel.LABELS.update(EXTRA)
assert not set(NAMES).difference(panel.LABELS)


@lru_cache(maxsize=128)
def titlebar(updates, ctx, version='v0.3', forced=False):
    im = Image.new('RGB', (296, 46), panel.INK)
    d = ImageDraw.Draw(im)
    d.text((0, 22), 'CHIZURU  /  '+version, anchor='lm', font=panel.font(19, True), fill=panel.GOLD)
    d.text((285, 22), f'觀測 {updates}', anchor='rm', font=panel.font(15, False), fill=panel.MINT)
    d.text((0, 44), 'PUNISH' if forced else 'PPO + NASH' if ctx else 'PPO',
           anchor='ls', font=panel.font(14, True), fill=panel.GREY)
    return np.asarray(im)[:, :, ::-1]


class Audio:
    """Collect only the core's PCM stream. No desktop or microphone capture."""
    class AV(ct.Structure):
        _fields_ = [('geometry', ct.c_uint * 4), ('aspect', ct.c_float),
                    ('fps', ct.c_double), ('rate', ct.c_double)]

    def __init__(self, core):
        self.core = ct.CDLL(core)
        cfg = self.AV()
        self.core.retro_get_system_av_info.argtypes = [ct.POINTER(self.AV)]
        self.core.retro_get_system_av_info.restype = None
        self.core.retro_get_system_av_info(ct.byref(cfg))
        self.rate = round(cfg.rate)
        self.fps = cfg.fps
        assert 30000 <= self.rate <= 192000 and 55 < self.fps < 65
        self.pcm = bytearray()
        cb = ct.CFUNCTYPE(ct.c_size_t, ct.c_void_p, ct.c_size_t)

        def capture(ptr, n):
            if ptr and n:
                self.pcm.extend(ct.string_at(ptr, n * 4))
            return n

        self.cb = cb(capture)
        self.core.retro_set_audio_sample_batch.argtypes = [cb]
        self.core.retro_set_audio_sample_batch.restype = None
        self.core.retro_set_audio_sample_batch(self.cb)


def ff(*args, pipe=False):
    return sp.Popen(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-nostdin', '-n', *map(str, args)],
                    stdin=sp.PIPE if pipe else None, creationflags=sp.CREATE_NO_WINDOW)


class Display:
    def __init__(self, dest, audio, version):
        self.dest, self.audio = dest, audio
        self.version = version
        pg.display.init()
        pg.mixer.init(audio.rate, -16, 2, 512)
        self.channel = pg.mixer.Channel(0)
        self.screen = pg.display.set_mode((1280, 720))
        pg.display.set_caption(f"KOF '98   /   CHIZURU AI {version}   /   LEVEL 8    SINGLE PLAY    REC")
        self.buf = bytearray()
        self.frames = self.samples = 0
        self.wav = wave.open(str(dest / 'game.wav'), 'wb')
        self.wav.setparams((2, 2, audio.rate, 0, 'NONE', 'not compressed'))
        self.vid = ff('-f','rawvideo','-s','1280x720','-pix_fmt','bgr24','-r','60','-i','pipe:0',
                      '-an','-c:v','libx264','-threads','5','-preset','veryfast','-crf','17',
                      '-pix_fmt','yuv420p',dest/'video.mp4',pipe=True)
        self.deadline = time.perf_counter()
        print('LIVE', dest, pg.mixer.get_init(), audio.fps, flush=True)

    def present(self, img):
        sound = self.audio.pcm
        self.samples += len(sound) // 4
        self.wav.writeframesraw(sound)
        self.buf.extend(sound)
        if len(self.buf) >= 9600 and self.channel.get_queue() is None:
            block = pg.mixer.Sound(buffer=bytes(self.buf))
            self.buf.clear()
            if self.channel.get_busy():
                self.channel.queue(block)
            else:
                self.channel.play(block)
        self.screen.blit(pg.image.frombuffer(img, (1280, 720), 'BGR'), (0, 0))
        pg.display.flip()
        self.vid.stdin.write(img)
        self.frames += 1
        self.deadline += len(sound) / (4 * self.audio.rate) if sound else 1 / self.audio.fps
        now = time.perf_counter()
        if self.deadline > now:
            time.sleep(self.deadline - now)
        elif now - self.deadline > .1:
            self.deadline = now

    def close(self):
        self.wav.close()
        self.vid.stdin.close()
        if self.vid.wait():
            raise RuntimeError('Recorder stopped unexpectedly')
        if self.frames and self.samples:
            # Match each recorded frame to the audio batch it came with.
            rate = round(self.samples * 60 / self.frames)
            dst = self.dest / f'Chizuru-{self.version}-Level8.mp4'
            mux = ff('-i',self.dest/'video.mp4','-i',self.dest/'game.wav',
                     '-map','0:v','-map','1:a','-c:v','copy','-af',
                     f'asetrate={rate},aresample=48000,apad,atrim=end_sample={800*self.frames}',
                     '-c:a','aac','-b:a','192k','-movflags','+faststart',dst)
            while mux.poll() is None:
                pg.event.pump()
                pg.time.wait(30)
            if mux.returncode:
                raise RuntimeError('Audio mux failed')
            print('SAVED', self.frames, self.samples, dst, flush=True)


def pick(d, net, rng):
    """A verified punish is deterministic. Don't draw or display a fake PPO vote."""
    if getattr(d,'cover_due',''):
        return d.pick_cover(rng)
    i = getattr(d, 'forced', None)
    if i is not None:
        key = d.choose(i)
        return key, (), dict(action=d.name, u=None, prob=None, game={}, source='punish_169')
    probs, _ = predict(net, d.observe())
    u = rng.random()
    c = np.cumsum(probs, dtype=np.float64)
    i = int(np.searchsorted(c/c[-1], u, side='right'))
    key = d.choose(i)
    top = tuple((NAMES[j], round(float(probs[j])*100, 1)) for j in probs.argsort()[::-1][:3] if probs[j]>0)
    info = dict(action=NAMES[i], u=u, prob=float(probs[i]), game=d.last_game, source='policy')
    if getattr(d,'c_starter',''):
        # The model probability belongs to the original vote, not the substituted normal.
        info.update(executed=d.name, starter=d.c_starter, source='range_confirm')
    return key, top, info


def route_label(route):
    names = {'5C':'站 C', '2C':'下 C', '6A':'前 A', 'seal':'零技', 'nor':'祝詞'}
    return ' → '.join(names[key] for key in route.split('_'))


def check_aes_opening(m,cpu):
    """Keep the normal pool check strict. The actual final boss has a different P2 flag."""
    r=m.r
    if (r[0xa7eb],r[0xa85d],r[0xa85e],cpu)!=(8,13,36,36):
        m.check(cpu)
        return False
    # Observed at the first playable boss frame on AES. No writes to RAM.
    obs=tuple(r[i] for i in (0x8170,0x8370,0x8271,0x8471,0x8238,0x8438,0x82d7,0x84d7))
    if (m.side,m.me,m.them)!=(0,0x8100,0x8300) or obs[:-1]!=(15,36,0,129,103,103,0) or obs[-1] not in (0,1):
        raise ValueError(f'Unexpected AES boss opening {obs}')
    return True


def play(m, net, book, dest, screen, sound, avoid_mirror=False, driver=SealDriver):
    r = m.r
    rng = np.random.default_rng(SEED)
    start = menu()
    marks = {len(menu(MENU[:n])): s for n,s in [(12,'two_points'),(16,'expert'),(24,'single'),(-1,'chizuru')]}
    active = finished = False
    new_stage = True
    stage = F = wait = last_end = wins = losses = peak = casts = 0
    points = [0, 0]
    cpu = h = p = -1
    stock = combo = 0
    action, top, status = '準備中', (), '選單與選角'
    forced, route = False, ''
    rounds = []
    trend = History()
    d = None
    holding = False
    with (dest/'frames.csv').open('x', newline='', encoding='utf8') as log, (dest/'decisions.jsonl').open('x', encoding='utf8') as choices, (dest/'contacts.csv').open('x',newline='',encoding='utf8') as contacts:
        impacts = csv.writer(contacts)
        impacts.writerow('game frame round_frame act opp_act stop opp_stop guard_flag'.split())
        wr = csv.writer(log)
        wr.writerow('frame stage round round_frame cpu p1 p2 action new_decision hp opp_hp my_act opp_act gap meter combo super_count pts_1 pts_2 clock_bcd cancelled updates confirm_route punish_169 tenzui_event seal_event'.split())
        while not finished or wait > 0:
            if any(e.type == pg.QUIT or (e.type == pg.KEYDOWN and e.key == pg.K_ESCAPE) for e in pg.event.get()):
                print('Stopped by viewer', flush=True)
                return
            if (not active and not finished and wait <= 0 and F > len(start)+300 and r[0xa83b] == 96
                    and 0 < r[0xa83a] < 48 and r[0x8238] == r[0x8438] == 103):
                cpu = r[0x8370]
                boss = check_aes_opening(m,cpu)
                if avoid_mirror and not stage and cpu == 15:
                    raise RuntimeError('Mirror detected before first input, stopping.')
                if new_stage:
                    stage += 1
                    points = [0, 0]
                    new_stage = False
                else:
                    assert cpu == rounds[-1]['cpu']
                d = driver(m,book)
                forced, route = False, ''
                action, top, status, active = '準備中', (), '實戰中', True
                first = F+1
                print('START',stage,points,cpu,panel.enemy(cpu),F,flush=True)
            k = start[F] if F < len(start) else 0
            new = cancelled = done = False
            playing = active
            sound.pcm.clear()
            if active:
                previous = word(r,m.me+114)
                d.events.clear()
                k = d.poll()
                if getattr(d,'wait_joe',False):
                    action,top,route,forced=d.name,(),'',False
                cancelled = 'abort' in d.events
                if k is None:
                    k, top, choice = pick(d,net,rng)
                    forced = choice['source']=='punish_169'
                    route = ''
                    new = True
                    action = d.name
                    choices.write(json.dumps(dict(frame=F+1,**choice))+'\n')
                if isinstance(d.current, ConfirmC):
                    route = d.current.route
                done = d.tick(k)
                if getattr(d,'cover_log',None) and d.cover_log[-1]['f']==d.frames:
                    with (dest/'guard_updates.jsonl').open('a',encoding='utf8') as updates:
                        updates.write(json.dumps(dict(frame=F+1,round=len(rounds)+1,**d.cover_log[-1]))+'\n')
            else:
                m.step(k)
                wait -= 1
                if F-last_end > 12000 and not finished:
                    raise RuntimeError('New round not detected')
            F += 1
            if not playing:
                holding = False
            if playing:
                h,p,x,y,gap,combo,stock,*_ = m.sample()
                a_stop,b_stop,guard_flag = contact(m)
                guarding = blocked(y,combo,a_stop,b_stop)
                if guarding and not holding:
                    impacts.writerow([len(rounds)+1,F,d.frames,x,y,a_stop,b_stop,guard_flag])
                holding = guarding
                trend.update(d.frames,h,p,done)
                if x in (176,177,186,187) and x != previous:
                    casts += 1
                peak = max(peak,combo)
                if d.frames > 8500:
                    raise RuntimeError('Round did not end')
                if done:
                    outcome = 'W' if h>p else 'L' if p>h else 'D'
                    if h != p:
                        points[int(h<p)] += 1
                    wins += int(h>p)
                    losses += int(h<p)
                    new_stage = max(points) == 2
                    finished = new_stage and (points[1] == 2 or boss)
                    active = False
                    wait = (530 if h>p else 265) if finished else 155
                    last_end = F
                    rounds.append(dict(stage=stage,round=len(rounds)+1,first=first,end=F,frames=d.frames,
                        cpu=cpu,enemy=panel.enemy(cpu),hp=h,enemy_hp=p,outcome=outcome,points=points.copy(),
                        boss=boss,supers=casts,max_combo=peak,updates=d.updates))
                    (dest/'results.json').write_text(json.dumps(rounds,ensure_ascii=False,indent=2),encoding='utf8')
                    status = ('全關通過' if h>p else '挑戰結束，不續關') if finished else ('過關' if new_stage else '回合結束')
                    print('END',stage,points,h,p,F,flush=True)
            ten = getattr(d,'ten_label','')
            event = '|'.join(s for s in d.events if s in ('confirmed_142','confirmed_158','tenzui_wake')) if playing else ''
            seal_event = '|'.join(s for s in d.events if s in ('confirmed_low_seal','seal_tech','seal_wake')) if playing else ''
            wr.writerow([F,stage,len(rounds)+int(active),d.frames if playing else 0,cpu,k,0,action if playing else '',
                int(new),h,p,x if playing else '',y if playing else '',gap if playing else '',stock,combo,casts,*points,
                r[0xa83b],int(cancelled),d.updates if d else 0,route if playing else '',int(playing and forced),event,seal_event])
            img = panel.render(m.c,stage,cpu,points,h,p,stock,action,top,combo,peak,casts,status,wins,losses)
            img[6:52,982:1278] = titlebar(d.updates if d else 0, bool(d and d.ctx), screen.version, forced)
            img[52:268,960:] = trend.render(False,h,p,stock,casts,wins,losses)[:,:,::-1]
            if route:
                img[313:360,975:1275] = panel.patch(300,47,route_label(route))
            if ten:
                img[313:360,975:1275] = panel.patch(300,47,ten)
            if d and d.ctx.startswith('ten-'):
                img[272:312,975:1275] = panel.patch(300,40,'天瑞倒地  /  起身選擇')
            if d and d.ctx.startswith('seal-'):
                img[272:312,975:1275] = panel.patch(300,40,'零技倒地  /  起身選擇')
            if d and d.ctx.startswith('recover-'):
                img[272:312,975:1275] = panel.patch(300,40,'被擋收手  /  NASH + 貝氏')
                img[362:400,975:1275] = panel.patch(300,38,f"防守配比    λ {100*d.last_game['lam']:.1f}%")
            if getattr(d,'wait_joe',False):
                img[272:312,975:1275] = panel.patch(300,40,'遠距觀察  /  防突進踢')
                img[362:400,975:1275] = panel.patch(300,38,'暫緩出手')
            if forced:
                img[272:312,975:1275] = panel.patch(300,40,'確反  /  擋住玉響後')
                img[362:400,975:1275] = panel.patch(300,38,'固定反擊，未抽選')
            screen.present(img)
            if F in marks:
                cv2.imwrite(str(dest/(marks[F]+'.png')),img)
            if playing and (d.frames == 480 or done):
                cv2.imwrite(str(dest/f'f{F:06}.png'),img)
            if F % 120 == 0:
                log.flush()
                choices.flush()
        cv2.imwrite(str(dest/'last.png'),img)
        print('STOP',F,stage,points,flush=True)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument('--avoid-first-mirror', action='store_true',
                     help='Delay Start by one frame on this AES setup. Stop before fighting if still a mirror.')
    versions = cli.add_mutually_exclusive_group()
    versions.add_argument('--base-policy', action='store_true', help='Use original v0.3 single C.')
    versions.add_argument('--confirm-only', action='store_true', help='Use v0.3+C without the 214D extension.')
    versions.add_argument('--tenzui-only', action='store_true', help='Use v0.3+T without the seal wake-up decision.')
    versions.add_argument('--reach-c', action='store_true', help='Test v0.3+R with range-aware 5C/2C confirms.')
    versions.add_argument('--guard-game', action='store_true', help='Post-block defence on top of v0.3+R.')
    args = cli.parse_args()
    version, driver, prefix = (('v0.3',Driver,'aes-v03-') if args.base_policy else
                               ('v0.3+C',PunishDriver,'aes-v03c-') if args.confirm_only else
                               ('v0.3+T',TenzuiDriver,'aes-v03t-') if args.tenzui_only else
                               ('v0.3+S',SealDriver,'aes-v03s-'))
    if args.reach_c:
        from reach_c import ReachDriver
        version, driver, prefix = 'v0.3+R', ReachDriver, 'aes-v03r-'
    if args.guard_game:
        from cover_driver import GuardDriver, attach_cover, CONFIG as DEF_CONFIG
        from cover import LABELS
        panel.LABELS.update(LABELS)
        version, driver, prefix = 'v0.3+G', GuardDriver, 'aes-v03g-'
    intro = 1098 + int(args.avoid_first_mirror)
    torch.set_num_threads(1)
    cv2.setNumThreads(1)
    net,book = load(MODEL)
    extra = []
    if issubclass(driver,TenzuiDriver):
        (enable if issubclass(driver,SealDriver) else attach)(book)
        extra = [ROOT/'v03/tenzui.py',CONFIG]
        if issubclass(driver,SealDriver):
            extra += [ROOT/'v03/seal_wake.py',SEAL_CONFIG]
        if args.reach_c or args.guard_game:
            extra.append(ROOT/'v03/reach_c.py')
        if args.guard_game:
            attach_cover(book)
            extra += [ROOT/'v03/cover.py',ROOT/'v03/cover_driver.py',DEF_CONFIG]
    dest = ROOT/'runs'/datetime.datetime.now().strftime(prefix+'%Y%m%d-%H%M%S-%f')
    meta = json.loads(MANIFEST.read_bytes())
    with Match(True) as m:
        m.side,m.me,m.them = 0,0x8100,0x8300
        audio = Audio(meta['core']['path'])
        for _ in range(intro):
            m.step(0)
        assert audio.pcm, 'No core audio'
        dest.mkdir(exist_ok=False)
        (dest/'manifest.json').write_text(json.dumps(dict(version=version,model_version='v0.3',
            model_sha256=digest(MODEL/'model/chizuru_ppo.pt'),seed=SEED,menu=MENU,level=8,points=2,slot=1,
            intro=intro,avoid_first_mirror=args.avoid_first_mirror,fps=audio.fps,rate=audio.rate,core=digest(meta['core']['path']),runtime=digest(HOME_DLL),
            telemetry={name:digest(REVIEW/name) for name in ('rate_strip.py','fight_review.py','turning_points.py','review.html','guard_audit.py')},
            source={str(p.relative_to(ROOT)):digest(p) for p in [Path(__file__).resolve(),ROOT/'panel.py',
                ROOT/'challenge.py',ROOT/'v03/strategy.py',ROOT/'v03/moves.py',ROOT/'v03/punish.py',MODEL/'games.json',*extra]}),indent=2),encoding='utf8')
        try:
            screen = Display(dest,audio,version)
            try:
                play(m,net,book,dest,screen,audio,args.avoid_first_mirror,driver)
            finally:
                screen.close()
        finally:
            pg.quit()
    if (dest/'decisions.jsonl').stat().st_size:
        report(dest)


if __name__ == '__main__':
    main()
