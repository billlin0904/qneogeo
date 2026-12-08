"""Reproduce each match, then resume live policy from identical prefixes for local probes."""
import csv
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ProcessPoolExecutor

os.environ["SDL_VIDEODRIVER"] = "dummy"
from play_guard_adjust import GuardAdjust, CounterMatch, play_vice as game, HERE
from fbneo_rollouts import block_started, guard_reaction_started

SOURCE = HERE/"jump_counter_playtest"/"series"/"20261208-213420-063742"


def cases(rows):
    for idx in range(1,len(rows)):
        old,cur = rows[idx-1:idx+1]
        if int(old["iori_animation"]) < 400 <= int(cur["iori_animation"]):
            yield "grab", idx
        if cur["vice_animation"] == "123" and old["vice_animation"] != "123":
            yield "air123", idx
        if cur["iori_decision"]=="neutral_offense" and cur["iori_pad"]=="288":
            yield "probe", idx
        if cur["vice_animation"]=="158" and old["vice_animation"]!="158":
            yield "cue158", idx


def metrics(data):
    caught = any(a["caught"] for a in data)
    hit = any(a["air_hit"] for a in data)
    guard = any(a["air_block"] for a in data)
    low = any(a["low_hit"] for a in data)
    return dict(caught=int(caught),air_hit=int(hit),air_block=int(guard),low_hit=int(low))


@game.torch.inference_mode()
def run_round(file):
    game.pg.display.init()
    game.pg.display.set_mode((1,1))
    game.torch.set_num_threads(1)
    models = game.arc.load_frame(game.arc.POLICY),game.arc.load(game.arc.BLUE)
    number=int(file.stem[-2:])
    with file.open() as f:
        rows=list(csv.DictReader(f))
    checks=list(cases(rows))
    result=[]
    with TemporaryDirectory() as folder, game.open_client(folder,True) as client:
        path=Path(folder)
        (path/"policy.json").write_bytes((SOURCE/"policy.json").read_bytes())
        baseline=None
        for kind,idx in [("baseline",-1),*checks]:
            rt=game.ContactRuntime()
            s=game.PanelSeries(path,0)
            m=CounterMatch(client,rt,s,rt.player(s),models,number,None)
            switch=max(0,idx-28)
            lo=max(0,idx-(7 if kind=="grab" else 0))
            end=min(len(rows),idx+(40 if kind=="air123" else 24))
            if baseline is None:
                end=len(rows)
            data=[]
            for t in range(end):
                r=rows[t]
                v,i=m.actors
                hp=m.hp
                if t==switch and kind!="baseline":
                    prior=m.mod
                    m.mod=GuardAdjust()
                    m.mod.up_left=prior.up_left
                    m.mod.braking=prior.braking
                    m.mod.frames_since_low_b=prior.frames_since_low_b
                pad=m.pad
                done=m.step(int(r["vice_pad"]))
                # The match stops updating m.actors at a terminal frame.
                a,b=game.fighters(client.ram()) if done else m.actors
                if kind=="baseline" or t<switch:
                    assert (pad,a.x,b.x,a.animation,b.animation,m.hp)==(
                        int(r["iori_pad"]),int(r["vice_x"]),int(r["iori_x"]),int(r["vice_animation"]),
                        int(r["iori_animation"]),(int(r["vice_hp"]),int(r["iori_hp"]))),(number,t+1,kind)
                air=123 in (v.animation,a.animation) and a.hitstop>0
                data.append(dict(caught=i.animation<400<=b.animation,
                            air_hit=air and m.hp[1]<hp[1] and b.routine==0x1b5f4,
                            air_block=air and (block_started(i,b) or guard_reaction_started(i,b)),
                            low_hit=97 in (i.animation,b.animation) and b.hitstop>0 and m.hp[0]<hp[0]
                                    and a.routine==0x1b5f4))
                if done:
                    break
            if kind=="baseline":
                assert len(data)==len(rows)
                baseline=data
            else:
                for arm,stream in (("original",baseline),("adjusted",data)):
                    result.append(dict(round=number,kind=kind,frame=idx+1,arm=arm,
                                       **metrics(stream[lo:end])))
    return result


if __name__=="__main__":
    files=sorted(SOURCE.glob("round-??.csv"))
    with ProcessPoolExecutor(max_workers=3) as pool:
        results=[]
        for group in pool.map(run_round,files):
            results.extend(group)
            print("checked",group[0]["round"],flush=True)
    with (HERE/"guard_adjust_trials.csv").open("w",newline="") as dest:
        writer=csv.DictWriter(dest,fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)
