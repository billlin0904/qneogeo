"""Play Vice against the anti-throw Iori with the airborne C punish enabled."""
import json

from play import HERE, TestMatch, play_vice
from jump_counter import JumpCounter


class CounterMatch(TestMatch):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.counter = JumpCounter()
        play_vice.pg.display.set_caption("KOF98 | P1 Vice vs P2 Iori | Jump C throw punish")
        path = self.session.dir / "policy.json"
        policy = json.loads(path.read_bytes())
        if "vice_jump_counter" not in policy:
            policy["vice_jump_counter"] = {"enabled": True, "landing_y": self.counter.height}
            path.write_text(json.dumps(policy, indent=2), encoding="utf-8")

    def step(self,human):
        old = self.actors
        done = super().step(human)
        if not done:
            began = self.mod.up_left == 5 and self.pad == 16 and old[0].animation != 158
            self.pad = self.counter.apply(self.frame+1,old,self.actors,self.pad,began,self.client.ram())
        return done


if __name__ == "__main__":
    play_vice.Match = CounterMatch
    play_vice.ROOT = HERE/"jump_counter_playtest"
    play_vice.main()
