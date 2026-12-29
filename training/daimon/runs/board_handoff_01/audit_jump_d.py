"""Read-only audit of Daimon's two paired Level 8 ten-round frame logs."""
import csv
from collections import Counter, defaultdict
from pathlib import Path

SHOW = (Path(__file__).resolve().parents[4] /
        "experiments/daimon_meter_cross/ppo10_v1/v1_5/v21/show")
FIELDS = ("daimon_pad daimon_act chizuru_act daimon_x chizuru_x daimon_hp "
          "chizuru_hp daimon_stop daimon_contact distance").split()


def read(folder, name):
    with (SHOW / folder / (name + ".csv")).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def load(folder):
    rounds = read(folder, "rounds")
    frames = defaultdict(list)
    for r in read(folder, "frames"):
        rows = frames[int(r["round"])]
        assert int(r["frame"]) == len(rows) + 1 and r["cpu_external_pad"] == "0"
        rows.append(r)
    assert len(rounds) == len(frames) == 10
    for r in rounds:
        assert len(frames[int(r["round"])]) == int(r["frames"])
    assert len({r["seed"] for r in rounds}) == 10
    return {r["seed"]: (int(r["round"]), frames[int(r["round"])]) for r in rounds}


def jump(r):
    # Consecutive decisions can have an identical action label.
    return "policy:ppo_jump_d" in r["events"] or "'v17_jump_d'" in r["events"]


def after_guard(rows, i):
    # Pre-input observations only. ACT 30 can be an uncontacted guard.
    return (i >= 16 and rows[i-2]["daimon_act"] == "31"
            and rows[i-1]["daimon_act"] == "2" and rows[i-1]["chizuru_act"] == "0"
            and rows[i-12]["chizuru_act"] == "108"
            and rows[i-12]["daimon_act"] == "30"
            and all(r["chizuru_act"] != "108" for r in rows[i-11:i]))


def damage(rows, i, length=43):
    start, end = rows[i-1], rows[min(i+length, len(rows))-1]
    return tuple(int(start[k])-int(end[k]) for k in ("daimon_hp", "chizuru_hp"))


def outcome(rows, i):
    lost, dealt = damage(rows, i)
    if lost or dealt:
        return "trade" if lost and dealt else "hurt" if lost else "hit"
    if any(r["daimon_act"] == "123" and r["chizuru_act"] in ("30", "36")
           and 0 < int(r["daimon_stop"]) < 100 and r["daimon_contact"] == "0"
           for r in rows[i:i+43]):
        return "blocked"
    return "neither"


def main():
    near = load("counter21-20261227-042004")
    far = load("far21-20261227-044511")
    assert near.keys() == far.keys()
    raw = duplicate = clipped = no_up = first_jump = 0
    by_policy, follows, guards = Counter(), Counter(), Counter()
    first_outcomes = Counter()
    for seed, (n, a) in near.items():
        m, b = far[seed]
        assert m == n
        cut = next((i for i, (x, y) in enumerate(zip(a, b))
                    if any(x[k] != y[k] for k in FIELDS)), min(len(a), len(b)))
        assert cut > 0
        for i, (x, y) in enumerate(zip(a[:cut], b[:cut])):
            if jump(x) or jump(y) or after_guard(a, i):
                assert jump(x) == jump(y) and x["action"] == y["action"]
        for tag, rows in (("near", a), ("far", b)):
            last = None
            for i, r in enumerate(rows):
                skip = tag == "far" and i < cut
                if after_guard(rows, i) and int(rows[i-1]["distance"]) <= 88:
                    if i < cut:
                        assert i+60 <= cut
                    if not skip:
                        gap = rows[i-1]["distance"]
                        guards[gap, r["action"], damage(rows, i, 60)] += 1
                        print("guard", tag, n, i+1, gap, r["action"], damage(rows, i, 60),
                              "action at +59", rows[i+59]["action"])
                if not jump(r):
                    continue
                raw += 1
                prev, last = last, i
                if i < cut:
                    assert i+43 <= cut  # no paired window splits at the divergence
                if skip:
                    duplicate += 1
                    continue
                out = outcome(rows, i)
                by_policy[r["action"], out] += 1
                clipped += int(i+43 > len(rows))
                no_up += int(not any(int(x["daimon_pad"]) & 16 for x in rows[i:i+43]))
                if prev is None:
                    first_jump += 1
                    first_outcomes[out] += 1
                if out == "blocked":
                    j = i + 48
                    assert j+43 <= len(rows)
                    if i < cut:
                        assert j+43 <= cut
                    assert rows[j-1]["daimon_act"] in ("2", "21")
                    follows[rows[j]["action"], damage(rows, j)] += 1
                    print("blocked", tag, n, i+1, j+1, rows[j-1]["distance"],
                          rows[j]["action"], damage(rows, j))
                if r["action"] == "v17_jump_d" or (n, i+1) in ((5, 2138), (8, 2486)):
                    up = next((k+1 for k in range(i, min(i+43, len(rows)))
                               if int(rows[k]["daimon_pad"]) & 16), None)
                    hurts = [(k+1, rows[k]["chizuru_act"]) for k in range(i, min(i+43, len(rows)))
                             if int(rows[k]["daimon_hp"]) < int(rows[k-1]["daimon_hp"])]
                    print("choice", tag, n, i+1, "gap", rows[i-1]["distance"], "->", r["distance"],
                          "up", up, "damage", damage(rows, i), "hits", hurts)
    assert first_jump == len(near)
    print("starts, raw, duplicate, kept, clipped, no-up", len(near), raw, duplicate,
          raw-duplicate, clipped, no_up)
    print("first jump per opening", first_jump, first_outcomes)
    print("policy & result", by_policy)
    print("after block", follows)
    print("after guard", guards)


if __name__ == "__main__":
    main()
