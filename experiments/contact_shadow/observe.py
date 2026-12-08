"""Replay contact.pt from Iori's perspective on one series of live telemetry."""
import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "value_net_v2_dynamics"))
from ablation import HERE as CHECKPOINTS, Model, columns, history


def read_round(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def inputs(rows):
    def state(name, kind=float):
        return np.array([kind(row[name]) for row in rows])

    views = []
    for a, b in (("iori", "kyo"), ("kyo", "iori")):
        h, k = state(a+"_hp"), state(b+"_hp")
        m, n = state(a+"_meter"), state(b+"_meter")
        x, y = state(a+"_x"), state(b+"_x")
        def wall(pos):
            return np.maximum(0, np.minimum(pos, 768-pos))
        views.append(np.column_stack([h,k,h-k,m,n,m-n,x,y,wall(x),wall(y),abs(x-y),state("seconds")]))
    return np.stack(views, axis=1).astype("float32")


@torch.inference_mode()
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("series", type=Path)
    args = parser.parse_args()
    results = json.loads((args.series/"results.json").read_bytes())
    paths = sorted(args.series.parent.parent.glob("match_*.csv"))
    checkpoint = torch.load(CHECKPOINTS/"contact.pt", weights_only=True, map_location="cpu")
    assert checkpoint["columns"] == columns("contact")
    net = Model(len(checkpoint["columns"])).eval()
    net.load_state_dict(checkpoint["weights"])
    traces, events, seen = [], {}, set()
    for path in paths:
        rows = read_round(path)
        if not rows or rows[0]["series"] != args.series.name:
            continue
        rnd = int(rows[0]["round"])
        result = results[rnd-1]
        frames = np.array([int(r["frame"]) for r in rows])
        assert np.all(np.diff(frames)==1) and rnd not in seen
        assert int(rows[-1]["terminal"]) and result["iori_hp"] == int(rows[-1]["iori_hp"])
        assert result["kyo_hp"] == int(rows[-1]["kyo_hp"])
        seen.add(rnd)
        base = inputs(rows)
        logits, future = net(torch.from_numpy(history(base, "contact")))
        win = logits.sigmoid().numpy()
        hp = future.numpy()*checkpoint["hp_scale"]
        lead = base[:,0,2]
        actual = lead[np.minimum(np.arange(len(rows))+240,len(rows)-1)] - lead
        side = np.sign(base[:,0,6]-base[:,0,7])
        previous_side = side[0]
        for i,row in enumerate(rows):
            event = ""
            if i:
                lost_self, lost_opp = base[i-1,0,:2]-base[i,0,:2]
                if lost_self==0 and lost_opp>0:
                    event = "dealt_1" if lost_opp==1 else "dealt_2plus"
                elif lost_self>0 and lost_opp==0:
                    event = "took_1" if lost_self==1 else "took_2plus"
                elif side[i] and previous_side and side[i]!=previous_side and lost_self==lost_opp==0:
                    event = "side_switch_no_damage"
                if event:
                    events.setdefault(event, []).append([100*(win[i]-win[i-1]), hp[i]-hp[i-1]])
            if side[i]:
                previous_side = side[i]
            traces.append([rnd, frames[i], int(row["iori_hp"]), int(row["kyo_hp"]),event,
                           float(win[i]), float(hp[i]),float(actual[i]),float(row["base_win_prob"]),
                           int(result["winner"]=="Iori"), int(row["terminal"])])
    assert len(seen)==len(results) and traces
    out = HERE/args.series.name
    out.mkdir(exist_ok=True)
    with (out/"shadow.csv").open("w",newline="",encoding="utf-8") as stream:
        writer=csv.writer(stream)
        writer.writerow(["round","frame","iori_hp","kyo_hp","event","contact_win","pred_hp240",
                         "actual_hp240","base_win","iori_won","terminal"])
        writer.writerows(traces)
    print("series",args.series.name,"rounds",len(seen),"frames",len(traces))
    for name, pairs in sorted(events.items()):
        print(name,len(pairs),"median delta pp / HP",np.median(pairs,axis=0))
    z=np.array([r[5:10] for r in traces if not r[-1]])
    print("Brier contact / live HP-only",np.mean((z[:,0]-z[:,4])**2),np.mean((z[:,3]-z[:,4])**2))
    print("HP MAE contact / zero",np.mean(abs(z[:,1]-z[:,2])),np.mean(abs(z[:,2])))


if __name__=="__main__":
    main()
