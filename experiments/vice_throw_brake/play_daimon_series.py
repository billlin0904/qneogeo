"""Run the current RekkaWake player in the native P1 seat against arcade Daimon."""
import csv
from dataclasses import replace
from datetime import datetime
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import wave

from play_rekka_wake import HERE, RekkaRuntime, play_vice as game
from iori_punish_arena import RUNTIME, read
from ground_cover import GroundCover
from jump_counter import JumpCounter
import numpy as np

FIXTURE = Path(game.TRAINING).parent / "build/rtx4080-runs/iori-multicnn-ppo-v1/per-frame/iori-vs-level8-daimon"


def reading(runtime, frame, fighters, ram):
    i, d = fighters
    meters = [ram[base+0x1e2] + min(1, ram[base+0xe9]/128) for base in (0x8100, 0x8300)]
    timer = ram[0xa83b]
    state = game.State(i.hp,d.hp,*meters,i.x,d.x,10*(timer>>4)+(timer&15))
    runtime.reading = runtime.evaluator.update(frame, state)
    runtime.apply_mode(runtime.reading.mode)


@game.torch.inference_mode()
def main():
    meta = read(RUNTIME)
    assert meta["difficulty"] == 8 and meta["mode"] == "single one-point"
    sources = json.loads((FIXTURE/"openings.json").read_bytes())
    assert len({s["sha256"] for s in sources}) == len(sources) == 10
    out = HERE/"daimon_arcade"/datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    out.mkdir(parents=True)
    (out/"policy.json").write_text(json.dumps(dict(difficulty=8, openings=sources,
        p1="Iori AI",p2="native CPU Daimon",seeds=list(range(98,108))), indent=2))
    game.torch.set_num_threads(1)
    game.pg.display.init()
    screen = game.pg.display.set_mode((912,672))
    clock = game.pg.time.Clock()
    series = game.PanelSeries(out,0)
    rt = RekkaRuntime()
    factory = rt.player(series)
    models = game.arc.load_frame(game.arc.POLICY), game.arc.load(game.arc.BLUE)
    results = []
    with TemporaryDirectory() as tmp, game.open_client(tmp,True) as client:
        audio = game.AudioCapture()
        print("LIVE",out,flush=True)
        for source in sources:
            n = source["number"]
            opening = FIXTURE/"openings"/f"{n:02}.state"
            assert hashlib.sha256(opening.read_bytes()).hexdigest() == source["sha256"]
            client.load(opening)
            game.native(client)
            ram = client.ram()
            actors = game.fighters(ram)
            assert [(p.character,p.hp) for p in actors] == [(27,103),(2,103)]
            assert ram[0x8471] == 129
            game.pg.display.set_caption(f"KOF98 | Iori vs CPU Level 8 Daimon | {n}/10")
            series.start(n)
            rt.evaluator = game.ContactEvaluator(rt.coef,rt.net,rt.scale)
            rt.note = ""
            reading(rt,0,actors,ram)
            bot = factory(actors,97+n,models,game.arc.ConfirmedPunishRoutes,0,ram)
            pad = next(bot)
            cover, counter = GroundCover(10), JumpCounter()
            video = Path(tmp)/f"video-{n}.mp4"
            wavpath = Path(tmp)/f"audio-{n}.wav"
            ff = ["ffmpeg","-hide_banner","-loglevel","error","-nostdin"]
            enc = None
            with wavpath.open("wb") as audiofile, wave.open(audiofile,"wb") as wav, (out/f"round-{n:02}.csv").open("x",newline="") as trace:
                wav.setparams((2,2,audio.rate,0,"NONE","NONE"))
                wr=csv.writer(trace)
                wr.writerow(["frame","iori_pad","decision","iori_hp","daimon_hp","iori_act","daimon_act","iori_routine","daimon_routine","iori_x","daimon_x","mode","rekka_knockdown","wake_low","daimon_hit","daimon_block","iori_grabbed"])
                for f in range(1,8501):
                    for event in game.pg.event.get():
                        if event.type == game.pg.QUIT:
                            raise KeyboardInterrupt
                    state = bot.gi_frame.f_locals
                    label = game.decision(bot)
                    wake_low = state.get("wake")==288 and pad==288 and state["oki"].starter=="crouchB"
                    audio.sound.clear()
                    client.step(pad,0)
                    wav.writeframesraw(audio.sound)
                    ram = client.ram()
                    raw = game.fighters(ram)
                    after = tuple(replace(a,hp=game.arc.health(a.hp,ram[0xa946+256*j],ram[0xd946+256*j])) for j,a in enumerate(raw))
                    i,d = after
                    knock = i.animation==150 and 0<d.hp<actors[1].hp and d.animation==288 and d.routine==0x01b5f4
                    wr.writerow([f,pad,label,i.hp,d.hp,i.animation,d.animation,i.routine,d.routine,i.x,d.x,rt.reading.mode,int(knock),int(wake_low),int(d.hp<actors[1].hp and d.routine==0x01b5f4),int(d.hitstop>0 and d.routine in (0x01d130,0x01d154) and d.contact_flags&32!=0),int(actors[0].animation<400<=i.animation)])
                    v = client.video_frame() if client._video is not None else None
                    if v:
                        pixels=np.frombuffer(v.data,"<u2").reshape(v.height,v.pitch//2)[:,:v.width].copy()
                        if enc is None:
                            enc=subprocess.Popen(ff+["-f","rawvideo","-pix_fmt","rgb565le","-s",f"{v.width}x{v.height}","-r","59.1856","-i","pipe:0","-vf","scale=608:448:flags=neighbor","-c:v","libx264","-preset","veryfast","-threads","2","-pix_fmt","yuv420p",str(video)],stdin=subprocess.PIPE)
                            enc.stdin.write(pixels.tobytes()*(f-1))
                        enc.stdin.write(pixels.tobytes())
                        screen.blit(game.pg.transform.scale(game.picture(v)[0],screen.get_size()),(0,0))
                        game.pg.display.flip()
                    if min(i.hp,d.hp)==0 or ram[0xa83a]==ram[0xa83b]==0:
                        break
                    reading(rt,f,after,ram)
                    pad=bot.send((raw,after,ram,v))
                    pad,_=cover.input(actors[::-1],raw[::-1],pad,game.decision(bot))
                    pad=counter.apply(f+1,actors[::-1],raw[::-1],pad,False,ram)
                    actors=after
                    clock.tick(59)
                else:
                    raise RuntimeError("Round did not end")
            enc.stdin.close()
            if enc.wait()!=0:
                raise RuntimeError("Video encoder failed")
            subprocess.run(ff+["-i",str(video),"-i",str(wavpath),"-c:v","copy","-c:a","aac","-movflags","+faststart",str(out/f"round-{n:02}.mp4")],check=True)
            results.append(dict(round=n,frames=f,iori_hp=i.hp,daimon_hp=d.hp,reason="KO" if min(i.hp,d.hp)==0 else "TIME"))
            (out/"results.json").write_text(json.dumps(results,indent=2))
            print(results[-1],flush=True)
    game.pg.quit()


if __name__=="__main__":
    main()
