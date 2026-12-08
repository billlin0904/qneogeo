"""Interactive opponent with the narrowly scoped Vice guard adjustments."""
import json

from play_jump_counter import CounterMatch, play_vice, HERE
from guard_adjust import GuardAdjust


class GuardMatch(CounterMatch):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.mod = GuardAdjust()
        play_vice.pg.display.set_caption("KOF98 | P1 Vice vs P2 Iori | Jump guard and throw defense")
        path = self.session.dir/"policy.json"
        policy = json.loads(path.read_bytes())
        if "vice_guard_adjust" not in policy:
            policy["vice_guard_adjust"] = {"air_act":123, "air_gap":100, "probe_brake_gap":45,
                                           "ground_throw_cue_gap":58}
            path.write_text(json.dumps(policy,indent=2),encoding="utf-8")


if __name__ == "__main__":
    play_vice.Match = GuardMatch
    play_vice.ROOT = HERE/"guard_adjust_playtest"
    play_vice.main()
