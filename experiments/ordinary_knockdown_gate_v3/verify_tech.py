"""Compare actual recorded throw escapes to patched Iori with the same P1 input.

Rebuild both emulator AND controller from F1 for each isolated branch. Earlier
escapes replay under the old policy. Do not feed opponent inputs into Iori.
"""
import argparse
import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent


def check(predicate, detail):
    if not predicate:
        raise RuntimeError(detail)


def neutral_from(play20, start):
    """Reproduce the recorded policy until the first enabled decision (1-based)."""
    approach = play20.OrdinaryWake._neutral_approach

    def gated(owner, t, p, q):
        if start is not None and t+1 >= start:
            return approach(owner, t, p, q)
        return play20.WakeV14.begin_neutral_throw(owner, t, p, q)

    return patch.object(play20.OrdinaryWake, "_neutral_approach", gated)


def test_edges(wake):
    def pair(a, b, opponent=0):
        return NS(character=27, animation=a), NS(character=opponent, animation=b)
    obj = NS(next_hop=0, tech_until=-1, tech_stop_until=-1, TECH_HOP_COOLDOWN=wake.TECH_HOP_COOLDOWN)
    before = pair(76, 240)
    for after in [pair(424, 240), before, pair(75, 76), pair(76, 75, 27)]:
        wake._observe_tech(obj, 10, before, after)
        check(obj.next_hop == 0, "unconfirmed or unrelated tech")
    after = pair(76, 75)
    wake._observe_tech(obj, 12, before, after)
    check(obj.next_hop == 13+wake.TECH_HOP_COOLDOWN, "tech window start")
    last = obj.next_hop
    wake._observe_tech(obj, 13, after, after)
    check(obj.next_hop == last, "should not refresh every frame")
    obj.next_hop = 300
    wake._observe_tech(obj, 15, before, after)
    check(obj.next_hop == 300, "longer existing cooldown")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("match", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--prior",choices=("original","hop"),default="original",
                        help="controller used in the input match")
    parser.add_argument("--benchmark", type=Path, default=Path("F:/Source/KOF98-AGI-Benchmark"))
    args = parser.parse_args()
    sys.path.insert(0, str(args.benchmark.resolve()))
    from arena.native_iori import NativeIori
    from arena.protocol import mask, buttons, score_state
    from arena.runtime import LAB, MANIFEST, emulator, sources, sha
    import play20
    test_edges(play20.OrdinaryWake)
    journal = (args.match/"frames.jsonl").read_bytes()
    meta = json.loads((args.match/"match.json").read_bytes())
    result = json.loads((args.match/"result.json").read_bytes())
    files, hashes = sources(NS(manifest=MANIFEST, lab=LAB, opening=None))
    check(sha(journal) == result["journal_sha256"] and meta["assets"] == hashes, "wrong replay")
    check(meta["group"] == "reference-ram" and meta["seed"] == 98, "wrong opponent settings")
    data = [json.loads(line) for line in journal.splitlines()]
    args.out.mkdir(parents=True, exist_ok=False)
    out = dict(original_journal=sha(journal), prior=args.prior,original_code=meta["players"]["p2"]["entry_sha256"],
               current_code=sha((HERE/"play20.py").read_bytes()),cases=[])
    hook = play20.OrdinaryWake._observe_tech

    def simulate(client, start=None, end=None):
        trace = []
        def gated(owner, t, before, after):
            if start is not None and t+1 >= start:
                hook(owner, t, before, after)
            elif args.prior == "hop":
                # Retain the first fix, but disable its later ground brake.
                hook(owner,t,before,after)
                owner.tech_until=-1
        with (patch.object(play20.OrdinaryWake, "_observe_tech", gated),
              neutral_from(play20, start+1 if start is not None else None),
              TemporaryDirectory(dir=args.out) as tmp):
            ai = NativeIori(Path(tmp), meta["seed"], HERE.parents[1], LAB)
            try:
                client.load(files["opening"])
                for row in data[:end]:
                    f = row["frame"]
                    pre = client.ram()
                    p2 = ai.choose(pre, f)
                    p1 = mask(row["keys"]["p1"])
                    client.step(p1, p2)
                    post = client.ram()
                    ai.after(post, f, p2, client.video_frame() if client._video is not None else None)
                    # NativeIori stores the committed RAM in physical P1/P2 order.
                    k,i = ai.post
                    check((k.character,i.character)==(0,27), "wrong seats")
                    if start is None or f <= start:
                        check(p2 == mask(row["keys"]["p2"]) and sha(post) == row["after_sha256"],
                              f"mismatch before branch F{f}")
                    trace.append(dict(f=f, hp=[k.hp,i.hp], acts=[k.animation,i.animation],
                                      gap=abs(k.x-i.x), pad=buttons(p2), kyo=buttons(p1),
                                      mode=ai.runtime.reading.mode))
                    if score_state(post)["reason"]:
                        break
            finally:
                ai.close()
        return trace

    def describe(trace, base):
        return dict(first_up=next((r["f"] for r in trace if "UP" in r["pad"]),None),
                    iori_loss=base[1]-trace[-1]["hp"][1], kyo_loss=base[0]-trace[-1]["hp"][0],
                    first_attack=next(([r["f"],r["acts"][1]] for r in trace
                                       if 80<=r["acts"][1]<240), None),
                    end=trace[-1]["f"])

    with TemporaryDirectory(dir=args.out) as tmp, emulator(files, Path(tmp), True) as client:
        original = simulate(client)
        check(len(original)==len(data), "baseline length")
        out["baseline_exact_frames"]=len(original)
        for i,r in enumerate(original):
            if r["acts"] != [75,76] or i and original[i-1]["acts"] == [75,76]:
                continue
            start = r["f"]
            end = min(len(data),start+play20.OrdinaryWake.TECH_HOP_COOLDOWN)
            new = simulate(client,start,end)
            before, after = original[start:end], new[start:]
            case=dict(tech=start, first_release=next(x["f"] for x in before if x["acts"][1]!=76),
                      first_change=next((x["f"] for x,y in zip(before,after) if x["pad"]!=y["pad"]),None),
                      old=describe(before,r["hp"]),new=describe(after,r["hp"]))
            print(json.dumps(case),flush=True)
            out["cases"].append(case)
            (args.out/f"tech_{start}.json").write_text(json.dumps(dict(old=before,new=after)),encoding="utf-8")
        check(out["cases"],"no confirmed techs")
        (args.out/"summary.json").write_text(json.dumps(out,indent=2),encoding="utf-8")
        check(not any(row["new"]["first_up"] for row in out["cases"]),"jump after tech")

if __name__=="__main__":
    main()

