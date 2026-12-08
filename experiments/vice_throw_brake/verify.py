"""Matched native branches against the recorded pads, keeping the human stream fixed."""
import argparse
import csv
import json
import sys
from collections import defaultdict
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from rules import ViceDefense

HERE = Path(__file__).resolve().parent
VICE = HERE.parent / "contact_shadow" / "vice"
SERIES = VICE / "series" / "20261208-203035-925789"
sys.path.insert(0, "F:/Source/KOF98-Vision-Lab/training")
from fbneo_client import FbneoClient
from fbneo_rollouts import fighters, guard_reaction_started, block_started


def read(path):
    with path.open(encoding="utf-8-sig") as src:
        return list(csv.DictReader(src))


def actors(client):
    ram = client.ram()
    result = []
    for seat, p in enumerate(fighters(ram)):
        alias, fallback = ram[0xa946 + seat * 256], ram[0xd946 + seat * 256]
        hp = 0 if p.hp == 255 and alias == 0 else next(n for n in (p.hp, alias, fallback) if n <= 120)
        result.append(replace(p, hp=hp))
    return tuple(result)


def check(now, row):
    for p, who in zip(now, ("vice", "iori")):
        for attr in ("character", "animation", "routine", "x", "y", "hp", "hitstop"):
            assert getattr(p, attr) == int(row[who+"_"+attr]), (row["frame"], who, attr)


def events(rows, grabs):
    cases = []
    for g in grabs:
        cases.append(("capture", int(g["frame"]), g["vice_context"]))
    for n, row in enumerate(rows[1:], 1):
        for key, act, kind in (("iori_animation", 97, "2B"), ("vice_animation", 123, "jump123"),
                               ("vice_animation", 158, "cue158")):
            if int(row[key]) == act and row[key] != rows[n-1][key]:
                cases.append((kind, n+1, ""))
    return sorted(cases, key=lambda c: c[1])


def branch(client, save, previous, initial, rows, start, case, flags, distance):
    kind, f, context = case
    client.load(save)
    mod = ViceDefense(*flags, brake_distance=distance)
    before, now = previous, initial
    end = min(len(rows), f + (22 if kind in ("cue158", "capture") else 16))
    # Score a target attempt close to its original onset. Warm-up starts earlier to allow braking.
    lo = max(start+1, f - (7 if kind == "capture" else 3))
    hits, blocks, grabs, jumps, brakes = [], [], [], [], []
    for t in range(start+1, end+1):
        row = rows[t-1]
        original = int(row["iori_pad"])
        # On tape the walk-in is pure forward from neutral_offense at short range
        # with both actors free. Suppress any alternate airborne/committed input.
        pad, action = mod.input(before, now, original, row["iori_decision"])
        if action == "brake":
            brakes.append(t)
        if action == "jump":
            jumps.append(t)
        client.step(int(row["vice_pad"]), pad)
        before, now = now, actors(client)
        if flags == (False, False):
            check(now, row)
        if t < lo:
            continue
        v0, i0 = before
        v, i = now
        if i0.animation < 400 <= i.animation and v.animation in (154, 160, 169, 182, 226):
            grabs.append((t, v.animation))
        if kind in ("2B", "jump123"):
            attacker0, attacker, defender0, defender = (i0,i,v0,v) if kind=="2B" else (v0,v,i0,i)
            act = 97 if kind=="2B" else 123
            if act in (attacker0.animation, attacker.animation) and attacker.hitstop > 0:
                if defender.hp < defender0.hp and defender.routine == 0x01B5F4:
                    hits.append(t)
                elif block_started(defender0,defender) or guard_reaction_started(defender0,defender):
                    blocks.append(t)
    return dict(kind=kind, frame=f, context=context, start=start, end=end, hit=int(bool(hits)),
                blocked=int(bool(blocks)), caught=int(bool(grabs)), detail_grabs=str(grabs),
                hit_frames=str(hits), block_frames=str(blocks), up_frames=str(jumps), brake_frames=str(brakes))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--brake-distance", type=int, default=55)
    args = ap.parse_args()
    conf = json.loads(Path("F:/Source/qneogeo-ppo-review/runs/cpu8_kyo/setup/manifest.json").read_bytes())
    captures = read(SERIES/"capture_events.csv")
    results = []
    with TemporaryDirectory() as tmp, FbneoClient(*(conf[k]["path"] for k in ("runtime","core","rom")),
                                                 conf["system_dir"], tmp) as client:
        save = Path(tmp)/"branch.state"
        for file in sorted(SERIES.glob("round-??.csv")):
            number = int(file.stem[-2:])
            rows = read(file)
            grouped = defaultdict(list)
            for case in events(rows, [g for g in captures if int(g["round"])==number]):
                grouped[max(0, case[1]-40)].append(case)
            client.load(VICE/"opening.state")
            before = now = actors(client)
            for start in range(len(rows)):
                if start in grouped:
                    client.save(save)
                    for case in grouped[start]:
                        for arm, flags in {"original":(False,False),"jump":(True,False),
                                           "brake":(False,True),"both":(True,True)}.items():
                            r = branch(client,save,before,now,rows,start,case,flags,args.brake_distance)
                            results.append(dict(round=number,arm=arm,**r))
                    client.load(save)
                row = rows[start]
                client.step(int(row["vice_pad"]),int(row["iori_pad"]))
                before, now = now, actors(client)
                check(now,row)
            print(number, len(rows), flush=True)
    with (HERE/f"branches_{args.brake_distance}.csv").open("w",encoding="utf-8-sig",newline="") as dest:
        writer = csv.DictWriter(dest,fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)


if __name__ == "__main__":
    main()
