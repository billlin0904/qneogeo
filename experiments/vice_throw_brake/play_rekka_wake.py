"""Ground-cover playtest with a shared knockdown-state fallback after Aoi Hana."""
from functools import partial
import json

from play_ground_cover import GroundCoverMatch, HERE, play_vice
from global_evaluator_v1_4 import WakeV14
from fbneo_rollouts import DOWN, B, LEFT, RIGHT, guard


class RekkaWake(WakeV14):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.rekka_hit = None
        self.chase_start = None
        self.grounded_down = False

    def observe(self, t, before, after, route):
        super().observe(t, before, after, route)
        i, opponent = after
        if i.character != 27 or opponent.character in (0, 36):
            return
        if min(i.hp, opponent.hp) <= 0 or i.hp < before[0].hp:
            self.rekka_hit = None
        elif (i.animation == 150 and opponent.hp < before[1].hp
              and opponent.animation == 288 and opponent.routine == 0x01B5F4):
            self.rekka_hit = t
            self.chase_start = None
            self.grounded_down = False
        elif self.rekka_hit is not None:
            if opponent.animation == 329 and opponent.routine == 0x01CD1C:
                self.grounded_down = True
            elif t-self.rekka_hit > 100 or opponent.animation not in (288, 303, 311, 315, 329, 72):
                self.rekka_hit = None

    def pad(self, frame, i, opponent, shield):
        original = super().pad(frame, i, opponent, shield)
        if self.rekka_hit is None or original is not None or shield or not self.grounded_down:
            return original
        rising = opponent.animation == 72 and opponent.routine == 0x01AC28
        if not rising and (opponent.animation, opponent.routine) != (329, 0x01CD1C):
            return original
        if i.animation not in (0, 1, 2, *range(21, 28), 45, 46) or i.hitstop > 0:
            return original
        gap = abs(i.x-opponent.x)
        if rising and self.rise_frame is not None and frame-self.rise_frame >= 21:
            if gap <= 43 and frame-self.rise_frame <= 24:
                self.rekka_hit = None
                self.starter = "crouchB"
                return DOWN | B
            if frame-self.rise_frame >= 24:
                self.rekka_hit = None
                return guard(i, opponent)
        if gap <= 43:
            return guard(i, opponent)
        if self.chase_start is None:
            self.chase_start = frame
        forward = RIGHT if i.x < opponent.x else LEFT
        if i.animation in (45, 46):
            return forward
        # The first forward tap can fall inside Iori's rekka recovery. Retry
        # while still walking, then hold forward once the dash actually starts.
        return 0 if (frame-self.chase_start) % 7 in (2, 3) else forward


class RekkaRuntime(play_vice.ContactRuntime):
    def player(self, session):
        factory = super().player(session)
        factory.__globals__["LiveWake"] = partial(RekkaWake, session=session, runtime=self)
        path = session.dir / "policy.json"
        policy = json.loads(path.read_bytes())
        policy["rekka_wake_fallback"] = "observed_grounded_knockdown_329_rise_72_low_or_guard"
        path.write_text(json.dumps(policy, indent=2), encoding="utf-8")
        return factory


if __name__ == "__main__":
    play_vice.Match = GroundCoverMatch
    play_vice.ContactRuntime = RekkaRuntime
    play_vice.ROOT = HERE / "rekka_wake_playtest"
    play_vice.main()
