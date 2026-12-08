"""Human Vice (P1) vs the frozen contact.pt Iori (P2), with native input traces."""
import csv
from dataclasses import fields, replace
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from play_contact import ContactEvaluator, ContactRuntime, HERE, TRAINING, torch
from global_evaluator_v1 import State
sys.path.insert(0, str(TRAINING/"live_kyo"))
from play_live_lex import human_pad, picture, controller, pg, open_client, native, AudioCapture
from iori_live_v4_player import arc, p2ram, DIGEST
from fbneo_rollouts import Fighter, fighters
from round_trace import decision
from game_panel import Panel, PanelSeries, WIDTH

ROOT = HERE/"vice"
OPENING = ROOT/"opening.state"


class Match:
    def __init__(self, client, rt, session, factory, models, number, log):
        client.load(OPENING)
        native(client)
        ram = client.ram()
        raw = fighters(ram)
        if [(p.character,p.hp) for p in raw] != [(29,103),(27,103)]:
            raise ValueError("Opening must be full-HP P1 Vice vs P2 Iori")
        self.client, self.rt, self.session = client,rt,session
        rt.evaluator = ContactEvaluator(rt.coef,rt.net,rt.scale)
        rt.note = ""
        self.frame = 0
        self.image = None
        self.hp = (103,103)
        session.winrate_history.clear()
        session.start(number)
        self.update(raw,ram)
        self.bot = factory(raw[::-1],97+number,models,arc.ConfirmedPunishRoutes,1,p2ram(ram))
        self.pad = next(self.bot)
        self.log = log
        if log:
            self.writer = csv.writer(log)
            self.writer.writerow(["frame","vice_pad","iori_pad","iori_decision","distance","seconds",
                                  "vice_meter","iori_meter","contact_win","contact_hp240","mode_applied",
                                  *[f"{who}_{f.name}" for who in ("vice","iori") for f in fields(Fighter)]])

    def update(self, actors, ram):
        vice, iori = actors
        def meter(base):
            return ram[base+0x1e2] + min(1,ram[base+0xe9]/128)
        clock = ram[0xa83b]
        s = State(iori.hp,vice.hp,meter(0x8300),meter(0x8100),iori.x,vice.x,(clock>>4)*10+(clock&15))
        self.rt.reading = self.rt.evaluator.update(self.frame,s)
        self.rt.apply_mode(self.rt.reading.mode)
        self.session.winrate_frame = self.frame
        prob = self.rt.reading.base_win_prob
        if not self.session.winrate_history or self.session.winrate_history[-1][1] != prob:
            self.session.winrate_history.append((self.frame,prob))
        return s

    def step(self, human):
        applied = self.rt.reading.mode
        label = decision(self.bot)
        self.client.step(human,self.pad)
        self.frame += 1
        ram = self.client.ram()
        raw = fighters(ram)
        actors = [replace(p,hp=arc.health(p.hp,ram[0xa946+256*i],ram[0xd946+256*i])) for i,p in enumerate(raw)]
        self.hp = tuple(p.hp for p in actors)
        self.distance = abs(raw[1].x-raw[0].x)
        s = self.update(actors,ram)
        if self.log:
            self.writer.writerow([self.frame,human,self.pad,label,self.distance,s.seconds,s.kyo_meter,s.iori_meter,
                                  self.rt.reading.base_win_prob,self.rt.evaluator.future,applied,
                                  *[getattr(p,f.name) for p in actors for f in fields(Fighter)]])
            if self.frame % 60 == 0:
                self.log.flush()
        mirror = None
        if self.client._video is not None:
            self.image, mirror = picture(self.client.video_frame())
        done = min(self.hp)==0 or ram[0xa83a]==ram[0xa83b]==0
        if not done:
            self.pad = self.bot.send((raw[::-1],actors[::-1],p2ram(ram),mirror))
        return done


@torch.inference_mode()
def main():
    torch.set_num_threads(1)
    pg.display.init()
    pg.font.init()
    controller.init()
    screen = pg.display.set_mode((912+WIDTH,756))
    pg.display.set_caption("KOF98 | P1 Vice vs P2 contact.pt Iori | 10 rounds")
    panel = Panel()
    models = arc.load_frame(arc.POLICY),arc.load(arc.BLUE)
    rt = ContactRuntime()
    out = ROOT/"series"/datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    out.mkdir(parents=True)
    policy = dict(p1="human Vice",p2="Iori AI",rounds=10,stage3=True,sha256=DIGEST,
                  opening_sha256=hashlib.sha256(OPENING.read_bytes()).hexdigest())
    (out/"policy.json").write_text(json.dumps(policy,indent=2))
    session = PanelSeries(out,0)
    results, scores = [], [0,0,0]
    phase, match, pad, log = "ready",None,None,None
    clock = pg.time.Clock()
    last_start = True
    with TemporaryDirectory() as tmp, open_client(tmp,True) as client:
        audio = AudioCapture()
        try:
            pg.mixer.init(audio.rate,-16,2,512)
            channel = pg.mixer.Channel(0)
        except pg.error:
            channel = None
        # Test the real game, side mapping and controller before exposing the opening.
        with TemporaryDirectory() as testdir:
            probe_dir=Path(testdir)
            (probe_dir/"policy.json").write_text(json.dumps(policy))
            probe_session=PanelSeries(probe_dir,0)
            probe=Match(client,rt,probe_session,rt.player(probe_session),models,1,None)
            for _ in range(12):
                probe.step(0)
        factory = rt.player(session)
        client.load(OPENING)
        native(client)
        for _ in range(3):
            client.step(0,0)
        image,_ = picture(client.video_frame())
        print("READY | native P1 Vice 29 vs P2 Iori 27 |",out,flush=True)
        try:
            while True:
                for e in pg.event.get():
                    if e.type==pg.QUIT or e.type==pg.KEYDOWN and e.key==pg.K_ESCAPE:
                        return
                if pad is None or not pad.attached():
                    if pad is not None and phase=="play":
                        phase="paused"
                    pad=next((controller.Controller(i) for i in range(controller.get_count()) if controller.is_controller(i)),None)
                    if pad:
                        print("CONTROLLER",pad.name,flush=True)
                start=pg.key.get_pressed()[pg.K_RETURN] or (pad and pad.get_button(pg.CONTROLLER_BUTTON_START))
                if start and not last_start:
                    if phase=="ready":
                        log=(out/f"round-{len(results)+1:02}.partial.csv").open("x",newline="",encoding="utf-8")
                        match=Match(client,rt,session,factory,models,len(results)+1,log)
                        phase="play"
                    elif phase=="paused":
                        phase="play"
                last_start=bool(start)
                if phase=="play":
                    audio.sound.clear()
                    done=match.step(human_pad(pad))
                    if match.image is not None:
                        image=match.image
                    if channel and audio.sound:
                        snd=pg.mixer.Sound(buffer=bytes(audio.sound))
                        if not channel.get_busy(): channel.play(snd)
                        elif channel.get_queue() is None: channel.queue(snd)
                    if done:
                        vh,ih=match.hp
                        idx=0 if vh>ih else 1 if ih>vh else 2
                        scores[idx]+=1
                        num=len(results)+1
                        results.append(dict(round=num,winner=("Vice","Iori","Draw")[idx],vice_hp=vh,iori_hp=ih,frames=match.frame))
                        log.close()
                        Path(log.name).rename(out/f"round-{num:02}.csv")
                        (out/"results.json").write_text(json.dumps(results,indent=2))
                        session.finish(match.frame)
                        phase="done" if num==10 else "ready"
                        # Header's legacy terminal display encodes the human seat as Kyo.
                        panel.last_result=dict(results[-1],winner=("Kyo","Iori","Draw")[idx])
                number=min(10,len(results)+1)
                screen.fill((20,22,26))
                screen.blit(pg.transform.scale(image,(912,672)),(0,0))
                panel.winrate_header(screen,912,session,number,phase,scores,10)
                status={"ready":"Options / Enter 開始下一局","done":"10 局結束","paused":"Options / Enter 繼續",
                        "play":rt.reading.mode if match else ""}[phase]
                for text,x,y in [(f"P1 拜斯   {scores[0]} － {scores[1]}   八神 P2",20,685),
                                 (f"第 {number} / 10 局   {status}",20,722),
                                 ("拜斯對策觀察",930,232),("雙方輸入與投技動作逐幀記錄",930,277)]:
                    panel.label(screen,panel.medium,text,x,y)
                pg.display.flip()
                clock.tick_busy_loop(59 if phase=="play" else 30)
        finally:
            if log and not log.closed: log.close()
            pg.quit()


if __name__=="__main__":
    main()
