"""Check the P2 opening and the next walk-in after a hit in local FBNeo.

No online client, recorded player keys or persistent emulator saves required.
Run with the same Python environment used for the benchmark.
"""
import argparse
import json
from contextlib import closing
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from verify_tech import HERE, check


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--benchmark", type=Path, default=HERE.parents[2]/"KOF98-AGI-Benchmark")
    args = parser.parse_args()
    sys.path.insert(0, str(args.benchmark))
    from arena.native_iori import NativeIori
    from arena.runtime import LAB, MANIFEST, emulator, sources, score_state

    files, _ = sources(SimpleNamespace(lab=LAB, manifest=MANIFEST, opening=None))
    right, left, down, up, jab = 128, 64, 32, 16, 1
    cases = {"walk": [right], "stop": [right]*6+[0], "idle": [0],
             "retreat": [left], "guard": [down | left], "jump": [up | right], "jab": [jab]}
    with TemporaryDirectory() as tmp, emulator(files, Path(tmp), True) as game:
        def sample(name, keys, original=False, frames=45, event="opening_heavy_yami"):
            game.load(files["opening"])
            path = Path(tmp)/(name + ("-old" if original else "-new"))
            with closing(NativeIori(path, 98, HERE.parents[1], LAB)) as agent:
                if original:
                    # Each series has its own generated coroutine namespace.
                    agent.player.__globals__["YamiBarai"] = sys.modules["play20"].m.KyoZoning
                rows = []
                for frame in range(1, frames + 1):
                    pad = agent.choose(game.ram(), frame)
                    game.step(keys[min(frame, len(keys))-1], pad)
                    ram = game.ram()
                    agent.after(ram, frame, pad, game.video_frame())
                    rows.append((pad, agent.fighters(ram)[1].animation, score_state(ram)["hp"]))
                events = map(json.loads, agent.session.logfile(1).read_bytes().splitlines())
                shots = [e["frame"] for e in events if e["event"] == event]
                return rows, shots

        for name, keys in cases.items():
            rows, shots = sample(name, keys)
            if name == "walk":
                check(shots == [8] and rows[7][0] == left | 2, "missing heavy input")
                check(rows[9][1] == 154, "236C failed to produce heavy Yami Barai")
                check(rows[22][2] == [103,103] and rows[23][2] == [92,103], "F24 damage")
            else:
                base, _ = sample(name, keys, original=True)
                check(not shots and all(r[1] != 154 for r in rows), name+" false positive")
                for f, (old, new) in enumerate(zip(base, rows), 1):
                    # The only permitted input change is preparing the diagonal at F6.
                    check(old[0] == new[0] or (f == 6 and old[0] == down
                          and new[0] == down | left), f"{name} changed keys at F{f}")
                    check(old[1:] == new[1:], f"{name} changed ACT or HP at F{f}")
            print(name, "OK", shots)

        # Shared first hit. Change only the opponent's behavior in recovery.
        # Continuous walking already reaches gap 151 before Iori is free.
        # At this distance a second nonlethal shot should be suppressed.
        _, shots = sample("too-close", [right], frames=96, event="repeat_heavy_yami")
        check(not shots, "repeat fired too close")
        print("too-close OK")
        opening = [right]*12 + [down | left]*7 + [right]*41
        for name, keys in cases.items():
            rows, shots = sample("after-" + name, opening + keys,
                                 frames=100, event="repeat_heavy_yami")
            check(rows[25][2] == [92,103], name + " opening hit missing")
            if name == "walk":
                check(len(shots) == 1 and rows[shots[0]-1][0] == left | 2,
                      "expected exactly one repeat motion")
                check(any(act == 154 for _,act,_ in rows[shots[0]:]),
                      "no heavy projectile on second approach")
                check(rows[-1][2][0] < 92, "second projectile did not connect")
            else:
                check(not shots, name + " triggered repeat without walking in")
            print("after-" + name, "OK", shots)


if __name__ == "__main__":
    main()
