"""Isolate the two Kyo crouch-C intercepts and a successful 2B approach.

The match supplies only P1 inputs to FBNeo. Iori always decides before the
current P1 input is read. Verify the original actions and RAM until each fork.
"""
import argparse
import csv
import json
from contextlib import nullcontext
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest.mock import patch

from verify_tech import HERE, check, neutral_from

# Frame boundaries belong to the regression fixture only, never the player.
CASES = ((274, 296, 420), (640, 665, 794), (1052, 1078, 1270))


def test_edges(game):
    """Probe both facings and delegation when a short approach is not active."""
    for x, forward in ((180, 64), (20, 128)):
        owner = object.__new__(game.OrdinaryWake)
        owner.tech_until = -1
        owner.started = owner.pressure = owner.trial = owner.active_v3 = owner.pending_v3 = None
        owner.run_start, owner.balanced_start = 0, None
        owner.runtime = NS(note="approach_dash")
        owner.followed_kyo = None
        p = NS(character=27, x=x, animation=1, y=0, hitstop=-1)
        q = NS(character=0, x=100, animation=1, y=0, hitstop=-1)
        with patch.object(game.WakeV14, "begin_neutral_throw", return_value=0) as base:
            check(owner._neutral_approach(1,p,q)==0, "must not re-press after release")
            base.return_value = forward
            check(owner._neutral_approach(2,p,q)==forward, "wrong walk direction")
            base.return_value = 0
            check(owner._neutral_approach(3,p,q)==forward, "second tap still armed")
            q.animation = 0
            check(owner._neutral_approach(4,p,q)==game.v.guard(p,q), "stop without guard")
            check(owner.run_start is None, "left stale dash state")
            q.animation = 21
            check(owner._neutral_approach(5,p,q)==game.v.guard(p,q), "missed crouch")
            base.return_value = None
            for target, name, value in ((q,"character",27), (q,"x",300), (p,"hitstop",2),
                                        (p,"y",10), (owner,"trial",True), (owner,"started",2),
                                        (owner,"pressure",True), (owner,"tech_until",77),
                                        (q,"animation",22)):
                owner.followed_kyo = (5,forward)
                with patch.object(target, name, value):
                    check(owner._neutral_approach(6,p,q) is None, f"wrong override {name}={value}")
            owner.followed_kyo = (5,forward)
            check(owner._neutral_approach(6+owner.WALK_IN_WATCH,p,q) is None, "stale brake")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("match", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--benchmark", type=Path, default=Path("F:/Source/KOF98-AGI-Benchmark"))
    args = parser.parse_args()
    sys.path.insert(0, str(args.benchmark.resolve()))
    from arena.native_iori import NativeIori
    from arena.protocol import mask, score_state
    from arena.runtime import LAB, MANIFEST, emulator, sources, sha
    import play20
    test_edges(play20)

    meta = json.loads((args.match/"match.json").read_bytes())
    journal = (args.match/"frames.jsonl").read_bytes()
    result = json.loads((args.match/"result.json").read_bytes())
    data = [json.loads(line) for line in journal.splitlines()]
    files, hashes = sources(NS(manifest=MANIFEST, lab=LAB, opening=None))
    check(sha(journal) == result["journal_sha256"] and meta["assets"] == hashes, "replay assets")
    check(len(data) == 1331 and meta["seed"] == 98 and meta["group"] == "reference-ram",
          "expected 1331-frame benchmark Kyo vs Stage3")
    args.out.mkdir(parents=True, exist_ok=False)
    report = dict(journal=sha(journal), original_code=meta["players"]["p2"]["entry_sha256"],
                  current_code=sha((HERE/"play20.py").read_bytes()), cases=[])

    def simulate(client, start=None, end=None):
        trace = []
        gate = neutral_from(play20, start) if start != 1 else nullcontext()
        with gate, TemporaryDirectory(dir=args.out) as tmp:
            ai = NativeIori(Path(tmp), meta["seed"], HERE.parents[1], LAB)
            try:
                client.load(files["opening"])
                for row in data[:end]:
                    f = row["frame"]
                    pre = client.ram()
                    a, b = ai.fighters(pre)
                    p2 = ai.choose(pre, f)
                    p1 = mask(row["keys"]["p1"])
                    client.step(p1, p2)
                    post = client.ram()
                    ai.after(post, f, p2, client.video_frame() if client._video is not None else None)
                    k, i = ai.post
                    same = p2 == mask(row["keys"]["p2"]) and sha(post) == row["after_sha256"]
                    if start is None or f < start:
                        check(same, f"mismatched prefix at F{f}")
                    trace.append(dict(frame=f, gap=abs(a.x-b.x), k_act=a.animation, i_act=b.animation,
                                      k_pad=p1, i_pad=p2, mode=ai.runtime.reading.mode,
                                      note=ai.runtime.note, k_post=k.animation, i_post=i.animation,
                                      i_routine=hex(i.routine), i_contact=hex(i.contact_flags),
                                      block=play20.fbneo_rollouts.guard_reaction_started(b,i),
                                      i_hitstop=i.hitstop,
                                      k_hp=k.hp, i_hp=i.hp, same=same, terminal=score_state(post)["reason"]))
                    if ai.done:
                        break
            finally:
                ai.close()
        return trace

    def describe(trace, initial):
        return dict(first_change=next((r["frame"] for r in trace if not r["same"]), None),
                    first_brake=next((r["frame"] for r in trace if r["note"]=="approach_brake"), None),
                    first_low=next((r["frame"] for r in trace if r["note"]=="approach_2B"), None),
                    blocks=[r["frame"] for r in trace if r["block"]],
                    iori_loss=initial["i_hp"]-trace[-1]["i_hp"],
                    kyo_loss=initial["k_hp"]-trace[-1]["k_hp"],
                    hp_changes=[[r["frame"],r["k_hp"],r["i_hp"]] for prev,r in zip([initial]+trace,trace)
                                if (r["k_hp"],r["i_hp"])!=(prev["k_hp"],prev["i_hp"])])

    def save(name, rows):
        with (args.out/name).open("x", encoding="utf-8-sig", newline="") as fp:
            writer = csv.DictWriter(fp, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    with TemporaryDirectory(dir=args.out) as tmp, emulator(files, Path(tmp), True) as client:
        old = simulate(client)
        check(len(old)==len(data), "early end")
        save("original.csv",old)
        report["baseline_exact_frames"]=len(old)
        for start,key,end in CASES:
            new = simulate(client,start,end)
            check(len(new)==end, "branch ended unexpectedly")
            before,after = old[start-1:end],new[start-1:]
            save(f"F{key}.csv", [dict(arm=arm, **r) for pair in zip(before,after)
                                for arm,r in zip(("original","patched"),pair)])
            case = dict(start=start, key=key, end=end, old=describe(before,old[start-2]),
                        new=describe(after,old[start-2]))
            report["cases"].append(case)
            print(json.dumps(case), flush=True)
        whole = simulate(client,1)
        save("from_start.csv",whole)
        report["fixed_tape"] = describe(whole,old[0]) | dict(
            frames=len(whole), hp=[whole[-1]["k_hp"],whole[-1]["i_hp"]], terminal=whole[-1]["terminal"])
        print(json.dumps(report["fixed_tape"]))
    (args.out/"summary.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    a,b,c=report["cases"]
    check((a["old"]["iori_loss"],c["old"]["iori_loss"])==(29,46), "unexpected baseline")
    check(b["new"]["first_change"] is None and b["new"]["kyo_loss"]==31, "lost the 2B confirm")
    for r in (a,c):
        check(r["key"] in r["new"]["blocks"], f"no confirmed block at F{r['key']}")
        check(r["new"]["iori_loss"]<r["old"]["iori_loss"], "failed interception check")


if __name__=="__main__":
    main()
