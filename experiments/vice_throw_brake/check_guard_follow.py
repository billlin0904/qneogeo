"""Branch all verified jump-D and ground-heavy-kick blocks from the recorded games."""
import csv
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ProcessPoolExecutor

os.environ["SDL_VIDEODRIVER"] = "dummy"
from play_guard_adjust import GuardMatch, play_vice as game, HERE
from play_guard_follow import FollowGuard, blocking

SOURCE = HERE/"guard_adjust_playtest"/"series"/"20261208-220430-301423"


@game.torch.inference_mode()
def evaluate(file):
    game.pg.display.init()
    game.pg.display.set_mode((1,1))
    game.torch.set_num_threads(1)
    models=game.arc.load_frame(game.arc.POLICY),game.arc.load(game.arc.BLUE)
    number=int(file.stem[-2:])
    with file.open() as f:
        rows=list(csv.DictReader(f))
    output=[]
    with TemporaryDirectory() as tmp,game.open_client(tmp,True) as client:
        path=Path(tmp)
        (path/"policy.json").write_bytes((SOURCE/"policy.json").read_bytes())
        anchors=[0]
        for anchor in anchors:
            rt=game.ContactRuntime()
            s=game.PanelSeries(path,0)
            m=GuardMatch(client,rt,s,rt.player(s),models,number,None)
            stream=[]
            end=min(len(rows),anchor+60) if anchor else len(rows)
            for frame in range(1,end+1):
                r=rows[frame-1]
                v,i=m.actors
                hp=m.hp
                if frame==anchor:
                    new=FollowGuard()
                    new.__dict__.update(vars(m.mod))
                    m.mod=new
                sent=m.pad
                done=m.step(int(r["vice_pad"]))
                a,b=game.fighters(client.ram()) if done else m.actors
                if not anchor or frame<=anchor:
                    assert (sent,a.x,b.x,a.animation,b.animation,m.hp)==(
                        int(r["iori_pad"]),int(r["vice_x"]),int(r["iori_x"]),int(r["vice_animation"]),
                        int(r["iori_animation"]),(int(r["vice_hp"]),int(r["iori_hp"]))),(number,frame)
                mark=""
                if blocking(b) and a.hitstop>0 and not (blocking(i) and v.hitstop>0):
                    mark="block"
                if m.hp[1]<hp[1] and b.routine==0x1b5f4:
                    mark="hurt"
                if i.animation<400<=b.animation:
                    mark="grab"
                if m.hp[0]<hp[0] and a.routine==0x1b5f4:
                    mark="counter"
                if mark:
                    stream.append((frame,mark,a.animation))
                if done:
                    break
            if not anchor:
                baseline=stream
                assert len(rows)==frame
                anchors.extend(f for f,kind,act in stream if kind=="block" and act in (123,107))
                continue
            move=int(rows[anchor-1]["vice_animation"])
            for arm,timeline in (("original",baseline),("follow",stream)):
                after=[(f,kind,act) for f,kind,act in timeline if anchor<f<=end]
                # Count chip as a verified block; direct damage and grabs have separate labels.
                f,kind,act=after[0] if after else (None,"none",None)
                output.append(dict(round=number,anchor=anchor,first_act=move,arm=arm,
                                   next_frame=f,next_result=kind,next_act=act,
                                   events=" ".join(f"{t}/{k}/{a}" for t,k,a in after)))
    return output


if __name__=="__main__":
    with ProcessPoolExecutor(max_workers=3) as pool:
        cases=[]
        for result in pool.map(evaluate,sorted(SOURCE.glob("round-??.csv"))):
            cases.extend(result)
            print("checked",len(result)//2,flush=True)
    with (HERE/"guard_follow_trials.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(cases[0]))
        w.writeheader()
        w.writerows(cases)
