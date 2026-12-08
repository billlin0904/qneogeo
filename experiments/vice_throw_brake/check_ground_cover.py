"""Replay the existing paired block windows with shorter ground-D follow guard."""
import csv
from concurrent.futures import ProcessPoolExecutor
from functools import partial

import check_guard_follow as replay
from ground_cover import GroundCover
from review_follow_playtest import RecordedMatch, SOURCE

OUT = replay.HERE / "ground_cover_sweep"
WINDOWS = (10, 16)


def run(task):
    file, window = task
    replay.SOURCE = SOURCE
    replay.GuardMatch = RecordedMatch
    replay.FollowGuard = partial(GroundCover, window)
    return window, replay.evaluate(file)


def key(row):
    return tuple(int(row[name]) for name in ("round", "anchor", "first_act"))


if __name__ == "__main__":
    with (SOURCE / "paired_follow_review.csv").open() as stream:
        reference = {key(r): r for r in csv.DictReader(stream) if r["arm"] == "played"}
    assert len(reference) == 71 and sum(k[2] == 123 for k in reference) == 28
    arms = {28: reference, **{w: {} for w in WINDOWS}}
    tasks = [(f, w) for f in sorted(SOURCE.glob("round-??.csv")) for w in WINDOWS]
    with ProcessPoolExecutor(max_workers=3) as pool:
        for window, rows in pool.map(run, tasks):
            for row in rows:
                k = key(row)
                if row["arm"] == "original":
                    assert row["events"] == reference[k]["events"], k
                else:
                    assert k not in arms[window]
                    arms[window][k] = row
            print("verified", window, "frames,", len(rows)//2, "anchors", flush=True)
    assert all(arm.keys() == reference.keys() for arm in arms.values())
    OUT.mkdir(exist_ok=True)
    with (OUT / "paired_windows.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("round", "anchor", "first_act", "ground_frames", "next_frame",
                         "next_result", "next_act", "counter", "hurt", "grab", "events"))
        for k in sorted(reference):
            for window, arm in arms.items():
                r = arm[k]
                events = r["events"]
                writer.writerow((*k, window, r["next_frame"], r["next_result"], r["next_act"],
                                 int("/counter/" in events), int("/hurt/" in events),
                                 int("/grab/" in events), events))
