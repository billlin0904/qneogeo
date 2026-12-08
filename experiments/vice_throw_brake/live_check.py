"""Closed-loop check of the first recorded throw with the original loaded models."""
import csv
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

os.environ["SDL_VIDEODRIVER"] = "dummy"
from play import HERE, TestMatch, play_vice as game


@game.torch.inference_mode()
def main():
    series = game.ROOT / "series" / "20261208-203035-925789"
    with (series / "round-01.csv").open() as src:
        rows = list(csv.DictReader(src))
    game.pg.display.init()
    game.pg.display.set_mode((1,1))
    game.torch.set_num_threads(1)
    models = game.arc.load_frame(game.arc.POLICY), game.arc.load(game.arc.BLUE)
    out = []
    for arm in ("original", "both"):
        with TemporaryDirectory() as tmp, game.open_client(tmp, True) as client:
            path = Path(tmp)
            (path/"policy.json").write_bytes((series/"policy.json").read_bytes())
            rt = game.ContactRuntime()
            session = game.PanelSeries(path, 0)
            match = TestMatch(client,rt,session,rt.player(session),models,1,None)
            match.mod.jump = match.mod.brake = False
            for row in rows[:565]:
                t = int(row["frame"])
                if arm == "both" and t == 477:
                    match.mod.jump = match.mod.brake = True
                pad = match.pad
                match.step(int(row["vice_pad"]))
                v,i = match.actors
                if (arm == "original" or t <= 477):
                    assert (v.x,i.x,v.animation,i.animation,pad) == tuple(int(row[k]) for k in
                         ("vice_x","iori_x","vice_animation","iori_animation","iori_pad")), (t, arm, pad)
                if t >= 477:
                    out.append(dict(arm=arm,frame=t,vice_act=v.animation,iori_act=i.animation,
                                    distance=abs(v.x-i.x),iori_hp=match.hp[1],iori_pad=pad))
    dest = HERE / "live_round01.csv"
    with dest.open("w",newline="") as stream:
        w = csv.DictWriter(stream,fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    print("Checked original pads and state for frames 1..565, experimental fork at F477.")


if __name__ == "__main__":
    main()
