"""Replay the December 8 follow-guard playtest, switching off the rule at contact."""
import csv
from concurrent.futures import ProcessPoolExecutor
import check_guard_follow as check
from play_guard_adjust import GuardAdjust, GuardMatch
from play_guard_follow import FollowGuard


class RecordedMatch(GuardMatch):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.mod = FollowGuard()


SOURCE = check.HERE/"guard_follow_playtest"/"series"/"20261208-221810-712985"


def compare(file):
    check.SOURCE = SOURCE
    check.GuardMatch = RecordedMatch
    check.FollowGuard = GuardAdjust
    rows = check.evaluate(file)
    for row in rows:
        row["arm"] = "played" if row["arm"] == "original" else "cover_disabled_at_block"
    return rows


if __name__ == "__main__":
    with ProcessPoolExecutor(max_workers=3) as pool:
        result = []
        for rows in pool.map(compare, sorted(SOURCE.glob("round-??.csv"))):
            result.extend(rows)
            print("verified round", rows[0]["round"] if rows else "without anchors", flush=True)
    with (SOURCE/"paired_follow_review.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(result[0]))
        writer.writeheader()
        writer.writerows(result)
